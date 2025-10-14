High-Level Overview (created by Gemini CLI)

  This is a RESTful API built with Python's FastAPI framework. It provides CRUD (Create, Read, Update,
  Delete) operations for a users table in a PostgreSQL database. The entire application is containerized
  using Docker and orchestrated with docker-compose.

  Key Components

   * `docker-compose.yml`: Defines two services:
       * db: A PostgreSQL 16 database instance. It's configured with a database named appdb, a user
         postgres, and a password postgres. The database port 5432 is mapped to the host, and data is
         persisted in a Docker volume named pgdata. A health check ensures the API only starts after the
         database is ready.
       * api: The FastAPI application itself, built from the app/ directory. It depends on the db service
         and connects to it using the DATABASE_URL environment variable. The API's port 8000 is mapped to
         the host.

   * `app/main.py`: The core of the application:
       * Uses FastAPI to define API endpoints.
       * Employs Pydantic models (UserIn, UserOut, UserPatch) for data validation and serialization.
       * Connects to the PostgreSQL database using the psycopg3 library.
       * Defines endpoints for:
           * POST /users: Create a user.
           * GET /users: List users.
           * GET /users/{user_id}: Get a user by their ID.
           * PATCH /users/{user_id}: Update a user.
           * DELETE /users/{user_id}: Delete a user.
           * PUT /users/upsert: Upsert a user based on email.
           * POST /transfer: Transfer a balance between users.
           * GET /users/by_meta: Get users by metadata.
           * GET /stats/total_balance: Get the total balance of all users.
       * The /health endpoint is intentionally broken to always return a 503 error, likely for testing
         purposes.

   * `How-to-run.md`: Provides detailed instructions for setting up, running, and testing the application
     using docker-compose and curl. It also explains how to use the Swagger UI for browser-based testing.

  Workflow

   1. `docker-compose up --build`: This command builds the api image from its Dockerfile and starts both
      the db and api services.
   2. The db service starts the PostgreSQL container.
   3. The api service waits for the db service to become healthy.
   4. Once the database is ready, the api service starts the FastAPI application.
   5. The FastAPI application connects to the database using the provided DATABASE_URL.
   6. The API becomes available at http://localhost:8000.

  Code Details

   * Database Connection: The db.py file (not shown, but inferred) likely manages the database connection
     pool. The get_conn function retrieves a connection from this pool.
   * Schema Initialization: The ensure_schema() function, called before each database operation, likely
     checks for the existence of the users table and other database objects, creating them if they are
     missing. The corresponding SQL is probably located in app/sql/init.sql.
   * Transactions: The code correctly uses conn.commit() and conn.rollback() to manage database
     transactions, ensuring data integrity. For instance, the transfer function is wrapped in a
     transaction to prevent partial updates.
   * JSONB Support: The use of psycopg.types.json.Json for the meta field indicates it's stored as a
     JSONB column in PostgreSQL, allowing for flexible and efficient querying of JSON data.

  In short, this is a well-structured microservice demonstrating best practices for building a REST API
  with FastAPI and PostgreSQL, including containerization, data validation, and transaction management.

