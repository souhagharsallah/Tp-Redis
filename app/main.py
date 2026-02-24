import os
import uuid
from flask import Flask, render_template, request, redirect, url_for, make_response

from .db import get_conn
from .auth import verify_password, check_login_limit, check_service_limit
from .redis_client import connect_redis
from .init_db import init_db

SESSION_TTL_SECONDS = 3600


def create_app() -> Flask:
    app = Flask(__name__)
    app.secret_key = os.getenv("FLASK_SECRET_KEY", "dev-secret")

    init_db()

    # Redis DB0 = sessions / limites
    r = connect_redis(0)
    # Redis DB1 = statistiques
    r1 = connect_redis(1)

    def get_session_id():
        return request.cookies.get("session_id")

    def get_current_user():
        session_id = get_session_id()
        if not session_id:
            return None

        user_id = r.get(f"session:{session_id}")
        if not user_id:
            return None

        conn = get_conn()
        cur = conn.cursor()
        cur.execute("SELECT id, username FROM users WHERE id = ?", (user_id,))
        row = cur.fetchone()
        conn.close()
        return dict(row) if row else None

    @app.get("/")
    def index():
        user = get_current_user()
        if not user:
            return redirect(url_for("login"))
        return render_template("home.html", username=user["username"], error=None)

    @app.get("/login")
    def login():
        return render_template("login.html", error=None)

    @app.post("/login")
    def login_post():
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        if not username or not password:
            return render_template("login.html", error="Veuillez remplir tous les champs.")

        conn = get_conn()
        cur = conn.cursor()
        cur.execute(
            "SELECT id, username, password_hash FROM users WHERE username = ?",
            (username,)
        )
        user = cur.fetchone()
        conn.close()

        if not user or not verify_password(password, user["password_hash"]):
            return render_template("login.html", error="Utilisateur ou mot de passe incorrect.")

        allowed_login, _ = check_login_limit(r, user["username"])
        if not allowed_login:
            return render_template("login.html", error="Connexion refusée (limite atteinte).")

        session_id = str(uuid.uuid4())
        r.setex(f"session:{session_id}", SESSION_TTL_SECONDS, str(user["id"]))

        #  Stats DB1 : 10 derniers utilisateurs connectés
        r1.lpush("last_users", user["username"])
        r1.ltrim("last_users", 0, 9)
        r1.zincrby("stats:logins", 1, user["username"])
        resp = make_response(redirect(url_for("index")))
        resp.set_cookie("session_id", session_id, httponly=True, samesite="Lax")
        return resp

    @app.get("/achat")
    def achat():
        user = get_current_user()
        if not user:
            return redirect(url_for("login"))

        sid = get_session_id()
        allowed, count, ttl = check_service_limit(r1, sid, "achat")
        if not allowed:
            return render_template(
                "home.html",
                username=user["username"],
                error=f"Impossible d'utiliser Achat. Réessayez après {ttl}s."
            )
        r1.zincrby("stats:service_by_user", 1, user["username"])
        r1.zincrby("stats:service_by_name", 1, "achat")
        return render_template(
            "service.html",
            username=user["username"],
            service="Achat",
            count=count,
            ttl=ttl
        )
        
        
    @app.get("/vente")
    def vente():
        user = get_current_user()
        if not user:
            return redirect(url_for("login"))

        sid = get_session_id()
        allowed, count, ttl = check_service_limit(r1, sid, "vente")
        if not allowed:
            return render_template(
                "home.html",
                username=user["username"],
                error=f"Impossible d'utiliser Vente. Réessayez après {ttl}s."
            )
        r1.zincrby("stats:service_by_user", 1, user["username"])
        r1.zincrby("stats:service_by_name", 1, "vente")
        return render_template(
            "service.html",
            username=user["username"],
            service="Vente",
            count=count,
            ttl=ttl
        )

    @app.get("/last-users")
    def last_users():
        user = get_current_user()
        if not user:
            return redirect(url_for("login"))

        users = r1.lrange("last_users", 0, 9)
        return render_template("last_users.html", users=users)
    
    @app.get("/stats")
    def stats():
        user = get_current_user()
        if not user:
            return redirect(url_for("login"))

        last_users = r1.lrange("last_users", 0, 9)
        top3_logins = r1.zrevrange("stats:logins", 0, 2, withscores=True)
        service_usage = r1.zrange("stats:service_by_name",0,-1,withscores=True)
        top_service = r1.zrevrange("stats:service_by_name", 0, 0, withscores=True)
        total_calls = sum(score for _, score in service_usage)
        return render_template(
            "stats.html",
            username=user["username"],
            last_users=last_users,
            top3_logins=top3_logins,
            service_usage=service_usage,
            top_service=top_service,
            total_calls=total_calls
        )
    
    @app.post("/logout")
    def logout():
        session_id = get_session_id()
        if session_id:
            r.delete(f"session:{session_id}")

        resp = make_response(redirect(url_for("login")))
        resp.delete_cookie("session_id")
        return resp

    return app
    

app = create_app()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)