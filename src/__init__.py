"""Reusable code for the DSCI 551 College Scorecard project.

Modules:
- config: validated settings from env vars / Streamlit secrets
- mysql_db: cached MySQL engine + parameterized query helpers
- queries: the seven workload queries + page option queries
- firebase_db: Firestore client + demo-subset query helpers
- artifacts: notebook-evidence path discovery and validation
- load_mysql: schema creation and idempotent cleaned-CSV loading
"""

__all__ = ["config", "mysql_db", "queries", "firebase_db", "artifacts", "load_mysql"]
