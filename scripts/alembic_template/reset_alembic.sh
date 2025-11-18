#!/bin/bash

echo "🗑️  Deleting alembic folder..."
rm -rf alembic/

echo "🔄 Reinitializing alembic..."
alembic init alembic

echo "📝 Copying custom env.py..."
cp alembic_env_template.py alembic/env.py

echo "✅ Alembic reset complete!"
echo "Now run: alembic revision --autogenerate -m 'initial_tables'"