# pyBudgie
Keep track of your budgies

[![Python support](https://img.shields.io/badge/python-3.12+-blue.svg)](https://devguide.python.org/#status-of-python-branches)
[![Django support](https://img.shields.io/badge/django-6.0+-brightgreen.svg)](https://djangoproject.com)
[![Tests status](https://github.com/jeroenpeters1986/pyBudgie/actions/workflows/ci.yml/badge.svg)](https://github.com/jeroenpeters1986/pyBudgie/actions)
[![Coverage](https://jeroenpeters1986.github.io/pyBudgie/badges/coverage.svg)](https://github.com/jeroenpeters1986/pyBudgie/actions)
[![Code style: black](https://img.shields.io/badge/code%20style-black-000000.svg)](https://github.com/python/black)

## Setup 
### Custom User Auth
settings.py
```
AUTH_USER_MODEL = 'budgie_account.BudgieUser'
```

### OpenAI image import
Set these environment variables for photographed breeding cards:
```
OPENAI_API_KEY=...
```

Optionally adjust the workings with:
```
OPENAI_IMAGE_MODEL=gpt-4.1-mini    ## Model of OpenAI
OPENAI_IMAGE_MAX_DIMENSION=2000    ## Increase when results are bad
```

### OpenAI image import
Set these environment variables for photographed breeding cards:
```
OPENAI_API_KEY=...
```

Optionally adjust the workings in your settings file with:
```
OPENAI_IMAGE_MODEL=gpt-4.1-mini    ## Model of OpenAI
OPENAI_IMAGE_MAX_DIMENSION=2000    ## Increase when results are bad
```

## Deploy
`make deploy` puts `origin/master` live on alwaysdata. It only runs from a clean local `master`
that matches `origin/master`, and first runs the same checks as CI (pylama and the tests) locally.
The packages in `.venv` must match `requirements.txt` and `requirements-dev.txt`.

Needs SSH access to alwaysdata, and a `.env.deploy` file (ignored by git)
with the API token and the server details. Start from the example:
```
cp .env.deploy.example .env.deploy
```

Once, to turn the folder on the server into a git checkout:
```
cd ~/pyBudgie
git init -b master
git remote add origin https://github.com/jeroenpeters1986/pyBudgie.git
git fetch origin
git reset origin/master
git status                       ## Shows what differs on the server
git reset --hard origin/master   ## Overwrites those differences
```

## Useful resources
 * https://djangowaves.com/tutorial/multiple-languages-in-Django/
 * https://docs.djangoproject.com/en/3.1/topics/testing/tools/
 * https://github.com/ripienaar/free-for-dev (for hosting, later on)
 * https://github.com/fabiocaccamo/django-admin-interface/
 * https://help.alwaysdata.com/en/languages/python/django/
 * https://books.agiliq.com/projects/django-admin-cookbook/en/latest/
 * https://stackoverflow.com/a/54531546 (url list for admin debugging)
 * https://docs.djangoproject.com/en/3.1/ref/databases/#connecting-to-the-database

## System requirements
 * Django 6.x or higher
 * (min) Python 3.12

## Install darn mysql client on MacOS
```
brew install mysql-client
export PKG_CONFIG_PATH="/opt/homebrew/opt/mysql-client/lib/pkgconfig" 
export MYSQLCLIENT_CFLAGS="-I/opt/homebrew/opt/mysql-client/include/mysql"
export MYSQLCLIENT_LDFLAGS="-L/opt/homebrew/opt/mysql-client/lib"
pip install -r requirements.txt
pip install -r requirements-dev.txt

```

### Author todo:
CSS-addition:
```css
select[multiple] {
   min-width: 20em;
}
```

```
#!/bin/bash

set -e

#
# An example hook script to verify what is about to be committed.
# Called by "git commit" with no arguments.  The hook should
# exit with non-zero status after issuing an appropriate message if
# it wants to stop the commit.
#
# To enable this hook, rename this file to "pre-commit".

source ~/.virtualenvs/pyBudgie/bin/activate
black .
pylama
coverage run manage.py test -v2 --noinput --settings=pybudgie.config.settings_test
coverage html
```
