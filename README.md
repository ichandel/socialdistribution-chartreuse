# CMPUT404 Project - SocialDistribution

Distributed social networking project for CMPUT 404.  
Project spec: https://uofa-cmput404.github.io/general/project.html

## Stack

- Python
- Django
- SQLite for local development
- PostgreSQL for deployment (via `DATABASE_URL`)

CMPUT404-project-socialdistribution

See [the web page](https://uofa-cmput404.github.io/general/project.html) for a description of the project.

Make a distributed social network!

## Local setup

From repository root:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```

Windows PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```

## Database configuration (US-62)

- Default (no `DATABASE_URL`): SQLite (`db.sqlite3`) for local development/testing.
- With `DATABASE_URL=postgres://...` (or `postgresql://...`): Django uses PostgreSQL.
- This supports the CMPUT 404 Part 2 requirement: SQLite locally, PostgreSQL on deployed nodes.

Example Linux/macOS PostgreSQL environment variables:

```bash
export DATABASE_URL="postgres://username:password@localhost:5432/socialdistribution"
python manage.py migrate
python manage.py runserver
```

## Run tests

Linux/macOS:

```bash
source .venv/bin/activate
python manage.py test
```

Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
python manage.py test
```

## Manual verification commands for US-62

```bash
# Verify all migrations are applied
python manage.py showmigrations authors entries follows interactions

# Run the US-62 index coverage test
python manage.py test interactions.tests.DatabaseIndexCoverageTests

# Check current DB backend selected by settings
python manage.py shell -c "from django.conf import settings; print(settings.DATABASES['default']['ENGINE'])"
```

## License

MIT License

Copyright (c) 2026 uofa-cmput404

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.

## Copyright

The authors claiming copyright, if they wish to be known, can list their names here...

* Ishaan Chandel
* Mohammed Al Robiay
* Ayub Ali
* Subhan Noor
* Divij Chawla

## AI Assistance Disclosure

I, Mohammed Al Robiay, used cursor as a development aid for brainstorming, debugging, and drafting code/templates/tests.

AI-assisted areas included:
- `authors/`
- `entries/`
- shared templates and docs (`templates/`, `docs/`)

All AI-suggested code was reviewed and edited before submission.

I, Ayub Ali, used Cursor and Claude Sonnet 4.6 as development aids for brainstorming, drafting code/templates test and debugging.

AI-assisted areas included:

- `interactions/`
- `entries/templates/entries/detail.html`
-  shared docs (`templates/`, `docs/`)

All AI-suggested code was reviewed, manually tested in the browser, and edited before submission.


Members who used AI tools such as Cursor, ChatGPT, Claude etc.:
- Mohammed Al Robiay
- Ishaan Chandel
- Ayub Ali
- Subhan Noor
