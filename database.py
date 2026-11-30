import psycopg2
from psycopg2 import Error


def get_db_connection():
    try:
        connection = psycopg2.connect(
            host="localhost",
            database="smart_placement_db",
            user="postgres",
            password="kaveri123",
            port="5432"
        )

        return connection

    except Error as e:
        print("Database connection error:", e)
        return None


if __name__ == "__main__":
    connection = get_db_connection()

    if connection:
        print("PostgreSQL Connected Successfully!")

        connection.close()