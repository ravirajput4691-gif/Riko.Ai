ASSISTANT_NAME = "Riko"

# Real phone numbers live in backend/contacts_local.py, which is gitignored
# so personal data never gets committed or shared. Add your own contacts
# there using the same 'name': '+countrycodephonenumber' format.
try:
    from backend.contacts_local import CONTACTS  # type: ignore
except Exception:
    CONTACTS = {}
