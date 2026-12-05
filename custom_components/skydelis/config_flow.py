import voluptuous as vol
from homeassistant import config_entries
from homeassistant.const import ATTR_UNIT_OF_MEASUREMENT
from homeassistant.helpers import selector

from .const import DOMAIN


class SkydelisFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input=None):
        errors = {}
        if user_input is not None:
            state = self.hass.states.get(user_input["power"])
            if state is None or state.attributes.get(ATTR_UNIT_OF_MEASUREMENT) not in {"W", "kW"}:
                errors["power"] = "wrong_unit"
            if not user_input["token"].strip():
                errors["token"] = "missing_token"
            if not errors:
                await self.async_set_unique_id(user_input["power"])
                self._abort_if_unique_id_configured()
                return self.async_create_entry(title=user_input["power"], data=user_input)

        sensor = selector.EntitySelector(selector.EntitySelectorConfig(domain="sensor"))
        password = selector.TextSelector(selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD))
        schema = vol.Schema({vol.Required("power"): sensor, vol.Required("threshold", default=5.0): vol.All(vol.Coerce(float), vol.Range(min=0, max=1e9)),
                             vol.Required("token"): password})
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)
