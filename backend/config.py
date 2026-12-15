import os

from dotenv import load_dotenv
from sqlalchemy import URL
load_dotenv()


class Config:
    SQLALCHEMY_DATABASE_URI = URL.create(
        drivername="postgresql+psycopg",
        username=os.getenv("POSTGRES_USER"),
        password=os.getenv("POSTGRES_PASSWORD"),
        host="localhost",
        port=5432,
        database=os.getenv("POSTGRES_DB"),
    )


    SQLALCHEMY_TRACK_MODIFICATIONS = False