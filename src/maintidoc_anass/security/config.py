"""Chargement de la configuration : .env local, jamais versionne."""
from dotenv import load_dotenv

load_dotenv()  # lit .env s'il existe ; les variables deja definies dans l'environnement priment