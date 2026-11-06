# Pike13 setup

1. In Pike13 (business admin) create a Desk-level API app / access token and put it in `.env` as `PIKE13_ACCESS_TOKEN`, with `PIKE13_SUBDOMAIN`.
2. **QR format (verify!)**: the code assumes the QR encodes the person id (`12345`, `pike13:12345`, or a URL containing `/people/12345`). Generate your own per-student QR cards if Pike13's member QR differs; edit `parse_person_id` in `src/pidemo/pike13.py`.
3. Endpoints used: `GET /api/v2/desk/people/:id` and `GET /api/v2/desk/visits?person_ids=&from=`. Confirm response fields against your account.

## Privacy
Only the student's **first name** and next class name/time are sent to the cloud LLM. Nothing is stored; no images leave the Pi. Get parental sign-off before showing this to students.
