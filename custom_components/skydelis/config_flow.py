import voluptuous as vol
from homeassistant import config_entries
from homeassistant.const import ATTR_UNIT_OF_MEASUREMENT
from homeassistant.helpers import selector

from .const import DOMAIN


ACCOUNT_ID = "skydelis_account"


class SkydelisFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    def account(self):
        return next((entry for entry in self._async_current_entries()
                     if entry.unique_id == ACCOUNT_ID), None)

    async def async_step_user(self, user_input=None):
        if self.account():
            return await self.async_step_device()
        # A previous installation with one distinct key can reuse its account.
        legacy = {e.data["token"].strip() for e in self._async_current_entries()
                  if e.data.get("token")}
        if len(legacy) == 1 and user_input is None:
            return await self.create_account(legacy.pop())
        return await self.account_form("user", user_input)

    async def create_account(self, token):
        await self.async_set_unique_id(ACCOUNT_ID)
        self._abort_if_unique_id_configured()
        return self.async_create_entry(title="Skydelis.lt", data={"token": token})

    async def account_form(self, step, user_input):
        errors = {}
        if user_input is not None:
            token = user_input["token"].strip()
            if token:
                if step == "reconfigure":
                    return self.async_update_reload_and_abort(
                        self._get_reconfigure_entry(), data_updates={"token": token})
                return await self.create_account(token)
            errors["token"] = "missing_token"
        password = selector.TextSelector(selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD))
        return self.async_show_form(step_id=step, errors=errors,
                                    data_schema=vol.Schema({vol.Required("token"): password}))

    async def async_step_device(self, user_input=None):
        account = self.account()
        if account is None:
            return self.async_abort(reason="account_missing")
        power_sensors = {
            state.entity_id: state for state in self.hass.states.async_all("sensor")
            if state.attributes.get(ATTR_UNIT_OF_MEASUREMENT) in {"W", "kW"}
        }
        errors = {}
        if user_input is not None:
            if user_input["power"] not in power_sensors:
                errors["power"] = "wrong_unit"
            else:
                await self.async_set_unique_id(user_input["power"])
                self._abort_if_unique_id_configured()
                return self.async_create_entry(title=user_input["power"],
                                               data={**user_input, "account_id": account.entry_id})
        options = [
            {"value": state.entity_id, "label": f"{state.name} ({state.entity_id})"}
            for state in power_sensors.values()
        ]
        sensor = selector.SelectSelector(selector.SelectSelectorConfig(
            options=options, mode=selector.SelectSelectorMode.DROPDOWN, sort=True
        ))
        schema = vol.Schema({
            vol.Required("power"): sensor,
            vol.Required("threshold", default=5.0): vol.All(vol.Coerce(float), vol.Range(min=0, max=1e9)),
        })
        return self.async_show_form(step_id="device", data_schema=schema, errors=errors)

    async def async_step_reconfigure(self, user_input=None):
        entry = self._get_reconfigure_entry()
        if entry.unique_id != ACCOUNT_ID:
            return self.async_abort(reason="use_account")
        return await self.account_form("reconfigure", user_input)
