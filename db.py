from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import QueuePool
from env import ENVIRONMENT,DB_URL

# Optimized for high-load (20k concurrent requests)
if ENVIRONMENT == "staging":
    pool_size = 20
    max_overflow = 30
    pool_timeout = 30
elif ENVIRONMENT == "prod":
    # Production: handle 20k concurrent requests
    pool_size = 50  # Base connections
    max_overflow = 100  # Can burst to 150 total connections
    pool_timeout = 60  # Wait up to 60s for connection
else:
    pool_size = 10
    max_overflow = 10
    pool_timeout = 30

engine = create_engine(
    DB_URL,
    poolclass=QueuePool,
    pool_size=pool_size,
    max_overflow=max_overflow,
    pool_timeout=pool_timeout,
    pool_pre_ping=True,  # Verify connections before use
    pool_recycle=1800,  # Recycle connections every 30 min
    echo_pool=False,  # Disable pool logging for performance
    pool_use_lifo=True  # Use LIFO for better connection reuse
)

# FastAPI-compatible session factory
# Instead of scoped_session (which uses thread-local storage),
# we use a regular sessionmaker that creates new sessions
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# For backward compatibility with existing code that uses Session()
Session = SessionLocal
