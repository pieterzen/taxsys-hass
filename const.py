"""Constants for the Taxsys integration."""

DOMAIN = "taxsys"

BASE_URL = "https://portaal.taxsys.nl/gvpapp"
GETXML_URL = f"{BASE_URL}/data/getxml.php"

# The portal is slow (5-10s is normal) and fingerprints TLS clients.
REQUEST_TIMEOUT = 30
IMPERSONATE = "chrome110"

# Poll interval in seconds. The portal data changes slowly; 5 minutes keeps
# live-GPS reasonably fresh without hammering a slow server.
SCAN_INTERVAL = 300

# Password salt used by the portal's client-side hashing: SHA512(SALT + plaintext).
DEFAULT_SALT = "BSA"
DEFAULT_COMPANY = "g-wda"
DEFAULT_LANGUAGE = "nl"

CONF_COMPANY_CODE = "company_code"
CONF_SALT = "salt"
CONF_LANGUAGE = "language"

# deeltype=1 is the upcoming/planned ride list. 2=participant card, 3=history.
DEELTYPE_UPCOMING = "1"
