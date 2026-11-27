# Final demo rehearsal results

27 November 2026. Used a separate SQLite database with two fictional SACCOs and 2,000 initial sessions. The original database SHA-256 was unchanged.

The full functional rehearsal used real HTTP requests with session cookies and CSRF tokens. Browser checks separately verified manager sign-in, grouped navigation, maintenance, report totals, logout, staff sign-in and saved audit information. This was a developer rehearsal; the participant usability study remains pending.

## Results

- All four fictional manager/staff accounts signed in and opened their SACCO registers.
- Invalid login returned the generic error; anonymous dashboard requests required sign-in.
- All main manager screens loaded, including the corrected seeded maintenance schedule.
- Seed report/CSV agreed: two sessions, five trips, 200 km and KSh 10,500.
- Foreign-SACCO sessions returned 404; staff manager-only requests returned 403.
- Manager created a vehicle, driver, route and assignment; overlapping assignment was rejected without a write.
- Staff saved a 40-km, KSh 2,500 return. Reversed readings and duplicate returns were rejected with record counts unchanged.
- Manager correction preserved the staff creator and recorded the manager as last editor.
- Service cost appeared once in expenses; report/CSV agreed on eight trips, 240 km, KSh 13,000 and KSh 11,900 after expenses.
- Empty and invalid reporting periods returned controlled pages.
- Staff signed out, lost protected access, and signed back in.
- Backup/restore passed SQLite integrity, foreign-key, count and relationship checks.
- Original database SHA-256 was unchanged.
- All four accounts signed in to the restored application; its report retained KSh 13,000.

## Fix and regression coverage

The seed command created a service record without copying its dates onto the vehicle. The maintenance list therefore showed no seeded service. The command now sets matching vehicle dates. `ClassroomSeedTests.test_seeded_service_appears_in_maintenance_with_matching_schedule` checks the dates, expense count and rendered maintenance page. All 99 tests passed.

The earlier current-driver fix remains covered. An unused `Vehicle` import in `core/views.py` was removed.

See [test output](demo-rehearsal-test-output.txt), [structured results](final-demo-rehearsal-results.json) and [browser report evidence](final-demo-report.png).
