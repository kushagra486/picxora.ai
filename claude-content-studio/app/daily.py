"""Create today's reel ideas without opening the dashboard (used by the daily Windows task)."""
import server

request, target = server.plan("daily", {})
if (server.ROOT / target).exists():
    print("Today's ideas already exist:", target)
else:
    job = {"kind": "daily", "request": request, "target": target, "log": ""}
    try:
        server.run_claude(job)
        print("Saved", target)
    except Exception as e:
        (server.LIB / "daily").mkdir(parents=True, exist_ok=True)
        (server.LIB / "daily-error.log").write_text(f"{e}\n{job['log']}", encoding="utf-8")
        raise SystemExit(str(e))
