"""Dremio connection management using dremio-simple-query."""
from typing import Optional, Tuple, Any
from contextlib import contextmanager
import time
import pandas as pd
import urllib3
import requests
from requests.adapters import HTTPAdapter, Retry
from dremio_simple_query.connect import DremioConnection as DremioCon
from src.data.settings import get_settings
from src.log_alert.sync_log import LogSystems
from src.log_alert.sync_alert import AlertSystems

log = LogSystems()
alert = AlertSystems()
settings = get_settings()
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

class ConnectionError(Exception):
    """Custom exception for connection errors."""
    pass

class QueryError(Exception):
    """Custom exception for query errors."""
    pass

class DremioConnection:
    """Manages connection and queries to Dremio using dremio-simple-query."""
    
    def __init__(self, max_retries: int = 3, timeout: int = 30) -> None:
        """Initialize Dremio connection with settings from environment.
        
        Args:
            max_retries: Maximum number of connection retry attempts
            timeout: Connection timeout in seconds
        """
        self.login_endpoint = f"{settings.DREMIO_HTTP_ENDPOINT}/apiv2/login"
        self.flight_endpoint = settings.DREMIO_GRPC_ENDPOINT
        self.username = settings.DREMIO_USERNAME
        self.password = settings.DREMIO_PASSWORD
        self._dremio: Optional[DremioCon] = None
        self.max_retries = max_retries
        self.timeout = timeout
        self._session = self._create_session()
        self.connect()
    
    def _create_session(self) -> requests.Session:
        """Create session with retry strategy.
        
        Returns:
            Configured requests Session
        """
        session = requests.Session()
        retries = Retry(
            total=self.max_retries,
            backoff_factor=0.5,
            status_forcelist=[500, 502, 503, 504]
        )
        session.mount('http://', HTTPAdapter(max_retries=retries))
        session.mount('https://', HTTPAdapter(max_retries=retries))
        return session
    
    def _get_auth_token(self) -> str:
        """Get authentication token from Dremio.
        
        Returns:
            Authentication token
            
        Raises:
            ConnectionError: If authentication fails
        """
        try:
            payload = {
                "userName": self.username,
                "password": self.password
            }
            
            response = self._session.post(
                self.login_endpoint,
                json=payload,
                verify=False,
                timeout=self.timeout
            )
            response.raise_for_status()
            token = response.json().get("token")

            if not token:
                raise ConnectionError("No token in response")
                
            return token
            
        except requests.exceptions.RequestException as e:
            log.log_message(level="ERROR", app="DREMIO_CONNECTION", message=f"Authentication failed: {str(e)}")
            alert.send_lark_message(
                level="ERROR",
                app="DREMIO_CONNECTION",
                module="AUTHENTICATION",
                message=f"Failed to authenticate: {str(e)}"
            )
            raise ConnectionError(f"Failed to authenticate: {str(e)}")
    
    @contextmanager
    def connection(self) -> Any:
        """Context manager for database connection.
        
        Yields:
            Active database connection
            
        Raises:
            ConnectionError: If connection fails
        """
        if not self._dremio:
            self.connect()
            
        try:
            yield self._dremio
        except Exception as e:
            log.log_message(level="ERROR", app="DREMIO_CONNECTION", message=f"Connection error: {str(e)}")
            alert.send_lark_message(
                level="ERROR",
                app="DREMIO_CONNECTION",
                module="CONNECTION",
                message=f"Connection error: {str(e)}"
            )
            self._dremio = None
            raise ConnectionError(f"Connection error: {str(e)}")
    
    def connect(self) -> None:
        """Establish connection to Dremio using dremio-simple-query.
        
        Raises:
            ConnectionError: If connection fails
        """
        attempt = 0
        while attempt < self.max_retries:
            try:
                log.log_message(level="INFO", app="DREMIO_CONNECTION", message=f"Attempting to connect to Dremio at `{settings.DREMIO_HTTP_ENDPOINT}`")
                token = self._get_auth_token()
                self._dremio = DremioCon(token, self.flight_endpoint)
                log.log_message(level="INFO", app="DREMIO_CONNECTION", message="Successfully connected to Dremio")
                return
                
            except Exception as e:
                attempt += 1
                if attempt == self.max_retries:
                    log.log_message(level="ERROR", app="DREMIO_CONNECTION", message=f"Failed to connect to Dremio after {self.max_retries} attempts")
                    log.log_message(level="ERROR", app="DREMIO_CONNECTION", message=f"Connection details: endpoint={self.flight_endpoint}")
                    alert.send_lark_message(
                        level="ERROR",
                        app="DREMIO_CONNECTION",
                        module="CONNECTION",
                        message=f"Failed to connect to Dremio: {str(e)}"    
                    )
                    raise ConnectionError(f"Failed to connect to Dremio: {str(e)}")
                    
                wait_time = 2 ** attempt  # Exponential backoff
                log.log_message(level="WARNING", app="DREMIO_CONNECTION", message=f"Connection attempt {attempt} failed, retrying in {wait_time} seconds")
                time.sleep(wait_time)
    
    def query_to_dataframe(self, query: str) -> Tuple[pd.DataFrame, str]:
        """Execute query and return results as pandas DataFrame along with the query.
        
        Args:
            query: SQL query string
            
        Returns:
            Tuple containing:
                - pandas.DataFrame containing query results
                - Original query string
            
        Raises:
            QueryError: If query execution fails
        """
        if not query or not query.strip():
            raise ValueError("Query cannot be empty")
            
        with self.connection() as conn:
            try:
                log.log_message(level="INFO", app="DREMIO_CONNECTION", message="Executing query")
                df = conn.toPandas(query)
                log.log_message(level="INFO", app="DREMIO_CONNECTION", message=f"Successfully executed query, returned {len(df)} rows")
                return df, query
                
            except Exception as e:  
                log.log_message(level="ERROR", app="DREMIO_CONNECTION", message=f"Query execution failed: {str(e)}")
                log.log_message(level="ERROR", app="DREMIO_CONNECTION", message=f"Query details: {query[:200]}..." if len(query) > 200 else query)
                raise QueryError(f"Failed to execute query: {str(e)}")
    
    def close(self) -> None:
        """Close the connection and clean up resources."""
        try:
            if self._dremio:
                if hasattr(self._dremio, "close") and callable(getattr(self._dremio, "close")):
                    self._dremio.close()
                self._dremio = None
                log.log_message(level="INFO", app="DREMIO_CONNECTION", message="Successfully closed Dremio connection")

            if self._session:
                self._session.close()
                
        except Exception as e:
            log.log_message(level="ERROR", app="DREMIO_CONNECTION", message=f"Error closing connection: {str(e)}")

    def __enter__(self) -> "DremioConnection":
        """Allow usage with 'with DremioConnection() as conn'."""
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        """Ensure resources are closed when exiting context."""
        self.close()
