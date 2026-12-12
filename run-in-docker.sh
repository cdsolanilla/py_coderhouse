pip install --upgrade pip
pip install -r /requirements.txt 
pip install openai anthropic pydantic python-dotenv

env

cd /app
export TZ="America/Argentina/Buenos_Aires" 
uwsgi --ini /uwsgi.ini --wsgi-file main.py
