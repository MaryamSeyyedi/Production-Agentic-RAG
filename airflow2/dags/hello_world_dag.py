from datetime import datetime, timedelta
import requests
import psycopg2

from airflow import DAG
from airflow.operators.python import PythonOperator

def hello_world():
    print("hello from airflow")
    return "success"

def check_services():
    
    try:
        # check API health
        response = requests.get(
            "http://rag-api:8000/api/v1/health", timeout=5
        )
        print(f"API health: {response.status_code}")
        
        # check db connection
        connection = psycopg2.connect(
            host="postgres",
            port=5432,
            database="rag_db",
            user="rag_user",
            password="rag_password"
        )
        print("DB connected successfully")
        connection.close()
        
        return "services are accessible"
    
    except Exception as e:
        print(f"service check failed: {e}")
        raise
    
    
    
# DAG config
default_args = {
    'owner': 'rag',
    'depends_on_past': False,
    'start_date': datetime(2026, 9, 20),
    'email_on_failure': False,
    'email_on_retry': False,
    'retries': 1,
    'retry_delay': timedelta(minutes=2)
}

# create DAG
dag = DAG(
    'hello_world_week1',
    default_args=default_args,
    description="hello world DAG for week 1",
    schedule=None,
    catchup=False,
    tags=["week1", "testing"]
)

# define tasks
hello_task = PythonOperator(
    task_id="hello_world",
    python_callable=hello_world,
    dag=dag
)

service_check_task = PythonOperator(
    task_id="check_services",
    python_callable=check_services,
    dag=dag
)

# set task dependencies
hello_task >> service_check_task