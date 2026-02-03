import mysql.connector

MYSQL_CONFIG = {
    "host": "localhost",
    "user": "root",
    "password": "naraayana",
    "database": "ml_db_collection"
}

def get_db():
    return mysql.connector.connect(**MYSQL_CONFIG)
