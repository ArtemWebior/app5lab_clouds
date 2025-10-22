import os
from flask import Flask, request, jsonify
from flask_mysqldb import MySQL
from flasgger import Swagger
from my_project.auth.route import user_bp, select_bp, api_bp, branch_bp

app = Flask(__name__)
Swagger(app)
app.config['MYSQL_CURSORCLASS'] = 'DictCursor'

# MySQL конфігурація через ENV
app.config['MYSQL_HOST'] = os.getenv('MYSQL_HOST', 'localhost')
app.config['MYSQL_USER'] = os.getenv('MYSQL_USER', 'root')
app.config['MYSQL_PASSWORD'] = os.getenv('MYSQL_PASSWORD', 'root')
app.config['MYSQL_DB'] = os.getenv('MYSQL_DB', 'lab4')
app.config['MYSQL_PORT'] = int(os.getenv('MYSQL_PORT', 3306))
app.config['MYSQL_SSL_DISABLED'] = True  # вимикаємо SSL для localhost

mysql = MySQL(app)

# Реєструємо всі блюпрінти
app.register_blueprint(branch_bp)
app.register_blueprint(user_bp)
app.register_blueprint(select_bp)
app.register_blueprint(api_bp)


# Тестовий маршрут
@app.route("/")
def root():
    return "Flask API працює. (/apidocs & /health/db)"


# Перевірка з’єднання з БД
@app.route("/health/db")
def health_db():
    """
    DB health check
    ---
    responses:
      200:
        description: Database reachable
    """
    try:
        cur = mysql.connection.cursor()
        cur.execute("SELECT 1")
        cur.close()
        return jsonify({"db": "ok"}), 200
    except Exception as e:
        return jsonify({"db": "error", "detail": str(e)}), 500


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080, debug=True)

@app.get("/api/users")
def users_list():
    """
    List users
    ---
    tags: [users]
    responses:
      200:
        description: List of users
    """
    cur = mysql.connection.cursor()
    cur.execute("""
        SELECT id AS user_id, full_name, phone_number, email, user_type
        FROM `User` ORDER BY id LIMIT 200
    """)
    rows = cur.fetchall()
    cur.close()
    return jsonify(rows), 200


@app.get("/api/users/<int:user_id>")
def users_get(user_id):
    """
    Get user by id
    ---
    tags: [users]
    parameters:
      - in: path
        name: user_id
        schema: {type: integer}
        required: true
    responses:
      200: {description: User}
      404: {description: Not found}
    """
    cur = mysql.connection.cursor()
    cur.execute("""
        SELECT id AS user_id, full_name, phone_number, email, user_type
        FROM `User` WHERE id=%s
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
    tags: [users]
    requestBody:
      required: true
      content:
        application/json:
          schema:
            type: object
            properties:
              full_name: {type: string}
              phone_number: {type: string}
              email: {type: string}
              user_type: {type: string, enum: [sender, receiver]}
            required: [full_name, phone_number, email, user_type]
    responses:
      201: {description: Created}
      400: {description: Bad request}
    """
    data = request.get_json(silent=True) or {}
    required = ["full_name", "phone_number", "email", "user_type"]
    if not all(data.get(k) for k in required):
        return jsonify({"error": "missing fields"}), 400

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
def users_update(user_id):
    """
    Update user
    ---
    tags: [users]
    parameters:
      - in: path
        name: user_id
        schema: {type: integer}
        required: true
    requestBody:
      required: true
      content:
        application/json:
          schema:
            type: object
            properties:
              full_name: {type: string}
              phone_number: {type: string}
              email: {type: string}
              user_type: {type: string, enum: [sender, receiver]}
    responses:
      200: {description: Updated}
      404: {description: Not found}
    """
    data = request.get_json(silent=True) or {}

    cur = mysql.connection.cursor()
    # перевіримо існування
    cur.execute("SELECT 1 FROM `User` WHERE id=%s", (user_id,))
    if not cur.fetchone():
        cur.close()
        return jsonify({"error": "not found"}), 404

    # часткове оновлення (залишаємо попередні значення, якщо поле не передали)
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
def users_delete(user_id):
    """
    Delete user
    ---
    tags: [users]
    parameters:
      - in: path
        name: user_id
        schema: {type: integer}
        required: true
    responses:
      200: {description: Deleted}
      404: {description: Not found}
    """
    cur = mysql.connection.cursor()
    cur.execute("DELETE FROM `User` WHERE id=%s", (user_id,))
    affected = cur.rowcount
    mysql.connection.commit()
    cur.close()
    if affected == 0:
        return jsonify({"error": "not found"}), 404
    return jsonify({"status": "deleted", "user_id": user_id}), 200
