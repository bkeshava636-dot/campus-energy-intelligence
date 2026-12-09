# Known Limitations — Campus Energy Intelligence

1. **No Authentication / RBAC**: Endpoints are unauthenticated for local/hackathon demonstration; production deployment requires API auth (e.g., JWT/OAuth2) and HTTPS.
2. **Real-Campus Hardware**: Accuracy has been benchmarked on the public **IIITD COMBED** dataset and **Digital Campus Simulator**; physical smart-meter + submeter validation on the target campus remains pending hardware installation.
3. **Partial Submetering in COMBED**: COMBED Academic Block submeters only Floor 3 lighting/UPS sockets and 4 AHUs (~47.06% of mains) and has no `water_pump` channel.
4. **SQLite Concurrency**: Default local storage uses SQLite (`campus_energy.db`); multi-worker production deployments should set `DATABASE_URL` to PostgreSQL/Supabase using `db/schema.sql`.
5. **Third-Party Deprecation Warnings**: 5 harmless deprecation warnings originate inside `starlette.testclient` and `pvlib` (`DatetimeIndex.dayofyear`).
