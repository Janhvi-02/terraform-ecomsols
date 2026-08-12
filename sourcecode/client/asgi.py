"""
uvicorn entry point for the Flask frontend.
Run from Ecomsols_final root:
    cd client
    ..\\venv_client\\Scripts\\python.exe -m uvicorn asgi:application --host 0.0.0.0 --port 5000 --reload
"""
from a2wsgi import WSGIMiddleware
from app import app as flask_app

application = WSGIMiddleware(flask_app)
