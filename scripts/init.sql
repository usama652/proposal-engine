-- PostgreSQL initialization script
-- Runs automatically on first container startup

-- Enable UUID extension
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pg_trgm";  -- For full-text search

-- Set timezone
SET timezone = 'UTC';
