export APP_OPENTUBEX_WEB_INVIDIOUS_HMAC_KEY="$(derive_entropy "${app_entropy_identifier}-invidious-hmac-key")"
export APP_OPENTUBEX_WEB_POSTGRES_PASSWORD="$(derive_entropy "${app_entropy_identifier}-postgres-password")"

# Invidious companion requires a key of exactly 16 characters
opentubex_web_companion_key="$(derive_entropy "${app_entropy_identifier}-companion-key")"
export APP_OPENTUBEX_WEB_COMPANION_KEY="${opentubex_web_companion_key:0:16}"
