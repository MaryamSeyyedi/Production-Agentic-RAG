from datetime import datetime, timedelta

from airflow import DAG
from airflow.operators.bash import BashOperator
from airflow.operators.python import PythonOperator

from airflow2.dags.arxiv_ingestion.tasks import (
    index_papers_to_opensearch,
    fetch_daily_papers,
    generate_daily_report,
    process_failed_pdfs,
    setup_environment
)



default_args = {
    "owner": "arxiv-curator",
    "depends_on_past": False,
    "start_date": datetime(2025, 8, 8),
    "email_on_failure": False,
    "email_on_retry": False,
    "retries": 2,
    "retry_delay": timedelta(minutes=30),
    "catchup": False,
}

dag = DAG(
    "arxiv_paper_ingestion",
    default_args=default_args,
    description="daily arxiv paper ingestion and processing pipeline",
    schedule="0 6 * * 1-5", # Monday-Friday at 6 AM UTC (excludes weekends)
    max_active_runs=1,
    catchup=False,
    tags=["arxiv", "papers", "ingestion", "week2"]
)


setup_task = PythonOperator(
    task_id="setup_environment",
    python_callable=fetch_daily_papers,
    dag=dag
)

fetch_task = PythonOperator(
    task_id="fetch_daily_papers",
    python_callable=fetch_daily_papers,
    dag=dag
)

retry_task = PythonOperator(
    task_id="process_failed_pdfs",
    python_callable=process_failed_pdfs,
    dag=dag
)

opensearch_task = PythonOperator(
    task_id="create_opensearch_placeholders",
    python_callable=index_papers_to_opensearch,
    dag=dag
)

report_task = PythonOperator(
    task_id="generate_daily_report",
    python_callable=generate_daily_report,
    dag=dag
)

cleanup_task = PythonOperator(
    task_id="cleanup_temp_files",
    bash_command="""
    echo "Cleaning up temporary files..."
    # Remove PDFs older than 30 days to manage disk space
    find /tmp -name "*.pdf" -type f -mtime +30 -delete 2>/dev/null || true
    echo "Cleanup completed"
    """ ,
    dag=dag
)

setup_task >> fetch_task >> [retry_task, opensearch_task] >> report_task >> cleanup_task