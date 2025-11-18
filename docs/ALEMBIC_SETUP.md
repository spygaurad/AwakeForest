## alembic init alembic
## alembic revision --autogenerate -m "initial_tables"

## 6. Edit the generated migration file
- Open alembic/versions/xxxxxx_initial_tables_with_postgis.py
- Add PostGIS extension at the very beginning of upgrade() function:
```
def upgrade() -> None:
    # Enable PostGIS extension FIRST
    op.execute('CREATE EXTENSION IF NOT EXISTS postgis;')
```
## Add imports in alembic/version/*_initial_tables.py
- import geoalchemy2
- from geoalchemy2 import types as ga_types
- update use of geoalchemy2.types.Geometry to ga_types.Geometry etc
## alembic upgrade head