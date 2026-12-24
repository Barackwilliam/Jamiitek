"""
Supabase pooler: session mode (port 5432) au transaction mode (port 6543).

Session mode inampa kila muunganisho wa Django nafasi yake kwa muda wote
unaokaa wazi, na Supabase free inaruhusu 15 tu. Crawler ilipopita tovuti
(Des 22 na 23 2026), kikomo kilifika na kurasa zikatoa 500.

Transaction mode (6543) inashirikisha miunganisho halisi kati ya maombi:
muunganisho unashikwa wakati wa swali/transaction tu. Mambo ya session
hayafai huko, kwa hiyo hapa:
- server-side cursors (.iterator() ya Postgres) zinazimwa, kwa sababu
  cursor iliyotajwa inaweza kufika kwenye muunganisho mwingine;
- psycopg2 haitumii prepared statements, kwa hiyo hakuna zaidi kinachohitajika.

Inawashwa yenyewe port ikiwa 6543, au DB_POOL_MODE=transaction.
"""

TRANSACTION_PORT = '6543'


def is_transaction_pooler(db, env):
    mode = (env.get('DB_POOL_MODE') or '').strip().lower()
    if mode:
        return mode == 'transaction'
    return str(db.get('PORT') or '') == TRANSACTION_PORT


def apply_pool_mode(db, env):
    """Inarekebisha mipangilio ya database `db` (dict ya DATABASES['default'])."""
    if db.get('ENGINE', '').endswith('postgresql') and is_transaction_pooler(db, env):
        db['DISABLE_SERVER_SIDE_CURSORS'] = True
    return db
