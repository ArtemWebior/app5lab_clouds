import os
from flask import Flask, request, jsonify
from flask_mysqldb import MySQL
from flasgger import Swagger
#check git actions
#check git actions
try:
    from my_project.auth.route import user_bp, select_bp, api_bp, branch_bp
except Exception:
    user_bp = select_bp = api_bp = branch_bp = None

app = Flask(__name__)
Swagger(app)

# MySQL config-
app.config['MYSQL_HOST'] = os.getenv('MYSQL_HOST', 'localhost')
app.config['MYSQL_USER'] = os.getenv('MYSQL_USER', 'root')
app.config['MYSQL_PASSWORD'] = os.getenv('MYSQL_PASSWORD', 'root')
app.config['MYSQL_DB'] = os.getenv('MYSQL_DB', 'appdb')   
app.config['MYSQL_PORT'] = int(os.getenv('MYSQL_PORT', 3306))
app.config['MYSQL_SSL_DISABLED'] = True
app.config['MYSQL_CURSORCLASS'] = 'DictCursor'

mysql = MySQL(app)

# Optional blueprints
for bp in (branch_bp, select_bp):
    if bp:
        app.register_blueprint(bp)

# Root
@app.route("/")
def root():
    return " Flask API працює. /apidocs & /health/db"

# Healthcheck DB
@app.route("/health/db")
def health_db():
    """
    DB health check
    ---
    tags:
      - health
    responses:
      200:
        description: Database reachable
      500:
        description: Database error
    """
    try:
        cur = mysql.connection.cursor()
        cur.execute("SELECT 1")
        cur.close()
        return jsonify({"db": "ok"}), 200
    except Exception as e:
        return jsonify({"db": "error", "detail": str(e)}), 500


# =============================
#   USERS CRUD (таблиця `User`)
# =============================

@app.get("/api/users")
def users_list():
    """
    List users
    ---
    tags:
      - users
    responses:
      200:
        description: List of users
    """
    cur = mysql.connection.cursor()
    cur.execute("""
        SELECT id AS user_id, full_name, phone_number, email, user_type
        FROM `User`
        ORDER BY id
        LIMIT 200
    """)
    rows = cur.fetchall()
    cur.close()
    return jsonify(rows), 200


@app.get("/api/users/<int:user_id>")
def users_get(user_id: int):
    """
    Get user by id
    ---
    tags:
      - users
    parameters:
      - in: path
        name: user_id
        schema:
          type: integer
        required: true
        description: ID користувача
    responses:
      200:
        description: User
      404:
        description: Not found
    """
    cur = mysql.connection.cursor()
    cur.execute("""
        SELECT id AS user_id, full_name, phone_number, email, user_type
        FROM `User`
        WHERE id=%s
    """, (user_id,))
    row = cur.fetchone()
    cur.close()
    if not row:
        return jsonify({"error": "not found"}), 404
    return jsonify(row), 200


@app.post("/api/users")
def users_create():
    """
    Create user
    ---
    tags:
      - users
    consumes:
      - application/json
    parameters:
      - in: body
        name: body
        required: true
        schema:
          type: object
          required:
            - full_name
            - phone_number
            - email
            - user_type
          properties:
            full_name:
              type: string
              example: "Artem Tsitsimirskyi"
            phone_number:
              type: string
              example: "0679914567"
            email:
              type: string
              example: "artemnulp@example.com"
            user_type:
              type: string
              enum:
                - sender
                - receiver
              example: "sender"
    responses:
      201:
        description: Created
      400:
        description: Bad request
    """
    data = request.get_json(silent=True) or {}
    required = ["full_name", "phone_number", "email", "user_type"]
    missing = [k for k in required if not data.get(k)]
    if missing:
        return jsonify({"error": f"Missing fields: {', '.join(missing)}"}), 400

    cur = mysql.connection.cursor()
    cur.execute("""
        INSERT INTO `User` (full_name, phone_number, email, user_type)
        VALUES (%s, %s, %s, %s)
    """, (data["full_name"], data["phone_number"], data["email"], data["user_type"]))
    mysql.connection.commit()
    new_id = cur.lastrowid
    cur.close()
    return jsonify({"user_id": new_id, **data}), 201


@app.put("/api/users/<int:user_id>")
def users_update(user_id: int):
    """
    Update user
    ---
    tags:
      - users
    consumes:
      - application/json
    parameters:
      - in: path
        name: user_id
        schema:
          type: integer
        required: true
      - in: body
        name: body
        required: true
        schema:
          type: object
          properties:
            full_name:
              type: string
              example: "Artem Tsitsimirskiy"
            phone_number:
              type: string
              example: "0679914567"
            email:
              type: string
              example: "artemnulp@example.com"
            user_type:
              type: string
              enum: [sender, receiver]
              example: "sender"
    responses:
      200:
        description: Updated
      404:
        description: Not found
    """
    data = request.get_json(silent=True) or {}

    cur = mysql.connection.cursor()
    cur.execute("SELECT 1 FROM `User` WHERE id=%s", (user_id,))
    if not cur.fetchone():
        cur.close()
        return jsonify({"error": "not found"}), 404

    cur.execute("""
        UPDATE `User`
        SET full_name = COALESCE(%s, full_name),
            phone_number = COALESCE(%s, phone_number),
            email = COALESCE(%s, email),
            user_type = COALESCE(%s, user_type)
        WHERE id=%s
    """, (
        data.get("full_name"),
        data.get("phone_number"),
        data.get("email"),
        data.get("user_type"),
        user_id
    ))
    mysql.connection.commit()
    cur.close()
    return jsonify({"status": "updated", "user_id": user_id}), 200


@app.delete("/api/users/<int:user_id>")
def users_delete(user_id: int):
    """
    Delete user
    ---
    tags:
      - users
    parameters:
      - in: path
        name: user_id
        schema:
          type: integer
        required: true
    responses:
      200:
        description: Deleted
      404:
        description: Not found
    """
    cur = mysql.connection.cursor()
    cur.execute("DELETE FROM `User` WHERE id=%s", (user_id,))
    affected = cur.rowcount
    mysql.connection.commit()
    cur.close()
    if affected == 0:
        return jsonify({"error": "not found"}), 404
    return jsonify({"status": "deleted", "user_id": user_id}), 200


# --- entrypoint ---
if __name__ == "__main__":
    # для локального запуску на ВМ
    app.run(host="0.0.0.0", port=8080, debug=True)

