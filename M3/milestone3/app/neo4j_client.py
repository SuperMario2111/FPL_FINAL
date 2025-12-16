# milestone3/app/neo4j_client.py

from typing import Any, Dict, List, Optional
from neo4j import GraphDatabase, Driver, Session
from .config import NEO4J_URI, NEO4J_USER, NEO4J_PASSWORD


class Neo4jClient:
    """
    Thin wrapper around the Neo4j Python driver.
    Used by:
      - test_final_queries.py
      - app/embedding_retrieval.py
      - retrieval_baseline, etc.
    """

    def __init__(self, uri: str = NEO4J_URI, user: str = NEO4J_USER, password: str = NEO4J_PASSWORD) -> None:
        self._uri = uri
        self._user = user
        self._password = password

        print(f"NEO4J_URI: {self._uri!r}")
        print(f"NEO4J_USER: {self._user!r}")
        print(f"NEO4J_PASSWORD is set: {bool(self._password)}")

        self._driver: Driver = GraphDatabase.driver(self._uri, auth=(self._user, self._password))

    def close(self) -> None:
        if self._driver is not None:
            self._driver.close()

    def _get_session(self) -> Session:
        return self._driver.session()

    def run_query(self, query: str, params: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        """
        Main method we use everywhere.

        Returns a list of dictionaries, one per row:
            [{"col1": value1, "col2": value2, ...}, ...]
        """
        with self._get_session() as session:
            result = session.run(query, params or {})
            return [record.data() for record in result]

    # Optional helper if you want
    def ping(self) -> bool:
        try:
            with self._get_session() as session:
                session.run("RETURN 1 AS ok").single()
            return True
        except Exception as e:
            print("[Neo4jClient] Ping failed:", repr(e))
            return False
