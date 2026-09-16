import os
from datetime import date

from flask import Flask, render_template, request, redirect, url_for, session, jsonify
import psycopg2
from psycopg2 import errors
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)

app.secret_key = os.getenv(
    "SECRET_KEY",
    "csc-passbook-secret-key"
)


def get_db_connection():
    database_url = os.getenv("DATABASE_URL")

    if database_url:
        return psycopg2.connect(database_url)

    return psycopg2.connect(
        host="localhost",
        database="csc_passbook",
        user="postgres",
        password=os.getenv("DB_PASSWORD")
    )

# =========================================================
# LOGIN
# =========================================================

@app.route("/", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        username = request.form.get("username")
        password = request.form.get("password")

        conn = get_db_connection()
        cur = conn.cursor()

        cur.execute(
            """
            SELECT user_id, username, role
            FROM users
            WHERE username = %s
            AND password = %s
            """,
            (username, password)
        )

        user = cur.fetchone()

        cur.close()
        conn.close()

        if user:

            session["user_id"] = user[0]
            session["username"] = user[1]
            session["role"] = user[2]

            return redirect(url_for("dashboard"))

        return render_template(
            "login.html",
            error="Invalid username or password"
        )

    return render_template("login.html")


# =========================================================
# DASHBOARD
# =========================================================

@app.route("/dashboard")
def dashboard():

    if "user_id" not in session:
        return redirect(url_for("login"))

    conn = get_db_connection()
    cur = conn.cursor()

    cur.execute(
        """
        SELECT COUNT(*)
        FROM customers
        """
    )

    total_customers = cur.fetchone()[0]

    cur.execute(
        """
        SELECT COUNT(*)
        FROM print_history
        """
    )

    total_prints = cur.fetchone()[0]

    cur.close()
    conn.close()

    return render_template(
        "dashboard.html",
        username=session.get("username"),
        total_customers=total_customers,
        total_prints=total_prints
    )


# =========================================================
# NEW PASSBOOK
# =========================================================

@app.route("/new-passbook", methods=["GET", "POST"])
def new_passbook():

    if "user_id" not in session:
        return redirect(url_for("login"))

    today = date.today()

    conn = get_db_connection()
    cur = conn.cursor()

    if request.method == "POST":

        customer_name = request.form.get(
            "customer_name",
            ""
        ).strip().upper()

        account_no = request.form.get(
            "account_no",
            ""
        ).strip()

        bank_customer_id = request.form.get(
            "bank_customer_id",
            ""
        ).strip()

        aadhaar_no = request.form.get(
            "aadhaar_no",
            ""
        ).strip()

        address = request.form.get(
            "address",
            ""
        ).strip()

        if (
            not customer_name
            or not account_no
            or not bank_customer_id
            or not aadhaar_no
            or not address
        ):

            cur.close()
            conn.close()

            return render_template(
                "new_passbook.html",
                passbook_no="",
                current_date=today.strftime("%d-%m-%Y"),
                error="Please fill all customer details."
            )

        try:

            cur.execute(
                """
                SELECT nextval(
                    pg_get_serial_sequence(
                        'customers',
                        'customer_id'
                    )
                )
                """
            )

            customer_id = cur.fetchone()[0]

            passbook_no = f"{customer_id:03d}"

            cur.execute(
                """
                INSERT INTO customers (
                    customer_id,
                    passbook_no,
                    customer_name,
                    account_no,
                    bank_customer_id,
                    aadhaar_no,
                    address,
                    occupation,
                    opening_date,
                    nomination_registered,
                    branch_name,
                    branch_address,
                    branch_phone,
                    issue_date
                )
                VALUES (
                    %s, %s, %s, %s, %s, %s, %s,
                    %s, %s, %s, %s, %s, %s, %s
                )
                """,
                (
                    customer_id,
                    passbook_no,
                    customer_name,
                    account_no,
                    bank_customer_id,
                    aadhaar_no,
                    address,
                    "",
                    today,
                    "",
                    "VAITARNA NAGAR (GHOTI)",
                    "SURVEY NO 40/2 OLD AGRA RD, AT AND POST GHOTI, TAL IGATPURI, NASHIK, MAHARASHTRA",
                    "02553-220981",
                    today
                )
            )

            conn.commit()

            cur.close()
            conn.close()

            return redirect(
                url_for(
                    "new_passbook_success",
                    customer_id=customer_id
                )
            )

        except errors.UniqueViolation:

            conn.rollback()

            cur.close()
            conn.close()

            return render_template(
                "new_passbook.html",
                passbook_no="",
                current_date=today.strftime("%d-%m-%Y"),
                error="Account No. or Customer ID already exists."
            )

        except Exception:

            conn.rollback()

            cur.close()
            conn.close()

            return render_template(
                "new_passbook.html",
                passbook_no="",
                current_date=today.strftime("%d-%m-%Y"),
                error="Unable to save customer. Please try again."
            )

    cur.execute(
        """
        SELECT COALESCE(MAX(customer_id), 0) + 1
        FROM customers
        """
    )

    next_customer_id = cur.fetchone()[0]

    next_passbook_no = f"{next_customer_id:03d}"

    cur.close()
    conn.close()

    return render_template(
        "new_passbook.html",
        passbook_no=next_passbook_no,
        current_date=today.strftime("%d-%m-%Y")
    )


# =========================================================
# NEW PASSBOOK SUCCESS
# =========================================================

@app.route("/new-passbook-success/<int:customer_id>")
def new_passbook_success(customer_id):

    if "user_id" not in session:
        return redirect(url_for("login"))

    conn = get_db_connection()
    cur = conn.cursor()

    cur.execute(
        """
        SELECT
            passbook_no,
            customer_name,
            account_no,
            bank_customer_id
        FROM customers
        WHERE customer_id = %s
        """,
        (customer_id,)
    )

    customer = cur.fetchone()

    cur.close()
    conn.close()

    if not customer:
        return redirect(url_for("dashboard"))

    return render_template(
        "new_passbook_success.html",
        customer=customer,
        customer_id=customer_id
    )


# =========================================================
# GENERATE PASSBOOK
# =========================================================

@app.route("/generate-passbook/<int:customer_id>")
def generate_passbook(customer_id):

    if "user_id" not in session:
        return redirect(url_for("login"))

    conn = get_db_connection()
    cur = conn.cursor()

    cur.execute(
        """
        SELECT
            customer_id,
            passbook_no,
            customer_name,
            account_no,
            bank_customer_id,
            aadhaar_no,
            address,
            occupation,
            opening_date,
            nomination_registered,
            branch_name,
            branch_address,
            branch_phone,
            issue_date
        FROM customers
        WHERE customer_id = %s
        """,
        (customer_id,)
    )

    customer = cur.fetchone()

    cur.close()
    conn.close()

    if not customer:
        return redirect(url_for("dashboard"))

    return render_template(
        "generate_passbook.html",
        customer=customer
    )


# =========================================================
# RECORD ACTUAL PRINT
# =========================================================

@app.route("/record-print/<int:customer_id>", methods=["POST"])
def record_print(customer_id):

    if "user_id" not in session:
        return jsonify({
            "success": False,
            "message": "Not logged in"
        }), 401

    conn = get_db_connection()
    cur = conn.cursor()

    try:

        cur.execute(
            """
            SELECT
                customer_id,
                passbook_no
            FROM customers
            WHERE customer_id = %s
            """,
            (customer_id,)
        )

        customer = cur.fetchone()

        if not customer:

            cur.close()
            conn.close()

            return jsonify({
                "success": False,
                "message": "Customer not found"
            }), 404

        cur.execute(
            """
            INSERT INTO print_history (
                customer_id,
                passbook_no,
                print_type
            )
            VALUES (
                %s,
                %s,
                %s
            )
            """,
            (
                customer[0],
                customer[1],
                "Passbook"
            )
        )

        conn.commit()

        cur.close()
        conn.close()

        return jsonify({
            "success": True
        })

    except Exception:

        conn.rollback()

        cur.close()
        conn.close()

        return jsonify({
            "success": False,
            "message": "Unable to record print"
        }), 500


# =========================================================
# SEARCH CUSTOMER
# =========================================================

@app.route("/search-customer", methods=["GET", "POST"])
def search_customer():

    if "user_id" not in session:
        return redirect(url_for("login"))

    search = request.values.get(
        "search",
        ""
    ).strip()

    customers = []

    if search:

        conn = get_db_connection()
        cur = conn.cursor()

        cur.execute(
            """
            SELECT
                customer_id,
                passbook_no,
                customer_name,
                account_no,
                bank_customer_id,
                aadhaar_no,
                address,
                issue_date
            FROM customers
            WHERE
                account_no ILIKE %s
                OR bank_customer_id ILIKE %s
                OR customer_name ILIKE %s
            ORDER BY customer_id DESC
            """,
            (
                f"%{search}%",
                f"%{search}%",
                f"%{search}%"
            )
        )

        customers = cur.fetchall()

        cur.close()
        conn.close()

    return render_template(
        "search_customer.html",
        customers=customers,
        search=search
    )


# =========================================================
# ALL CUSTOMERS
# =========================================================

@app.route("/customers")
def customers():

    if "user_id" not in session:
        return redirect(url_for("login"))

    conn = get_db_connection()
    cur = conn.cursor()

    cur.execute(
        """
        SELECT
            customer_id,
            passbook_no,
            customer_name,
            account_no,
            bank_customer_id,
            aadhaar_no,
            address,
            issue_date
        FROM customers
        ORDER BY customer_id DESC
        """
    )

    customer_list = cur.fetchall()

    cur.close()
    conn.close()

    return render_template(
        "customers.html",
        customers=customer_list
    )


# =========================================================
# CUSTOMER VIEW
# =========================================================

@app.route("/customer/<int:customer_id>")
def view_customer(customer_id):

    if "user_id" not in session:
        return redirect(url_for("login"))

    conn = get_db_connection()
    cur = conn.cursor()

    cur.execute(
        """
        SELECT
            customer_id,
            passbook_no,
            customer_name,
            account_no,
            bank_customer_id,
            aadhaar_no,
            address,
            occupation,
            opening_date,
            nomination_registered,
            branch_name,
            branch_address,
            branch_phone,
            issue_date
        FROM customers
        WHERE customer_id = %s
        """,
        (customer_id,)
    )

    customer = cur.fetchone()

    cur.close()
    conn.close()

    if not customer:
        return redirect(url_for("customers"))

    return render_template(
        "customer_view.html",
        customer=customer
    )


# =========================================================
# EDIT CUSTOMER - GET
# =========================================================

@app.route("/edit-customer/<int:customer_id>", methods=["GET", "POST"])
def edit_customer(customer_id):

    if "user_id" not in session:
        return redirect(url_for("login"))

    conn = get_db_connection()
    cur = conn.cursor()

    if request.method == "POST":

        customer_name = request.form.get(
            "customer_name",
            ""
        ).strip().upper()

        account_no = request.form.get(
            "account_no",
            ""
        ).strip()

        bank_customer_id = request.form.get(
            "bank_customer_id",
            ""
        ).strip()

        aadhaar_no = request.form.get(
            "aadhaar_no",
            ""
        ).strip()

        address = request.form.get(
            "address",
            ""
        ).strip()

        if (
            not customer_name
            or not account_no
            or not bank_customer_id
            or not aadhaar_no
            or not address
        ):

            cur.execute(
                """
                SELECT
                    customer_id,
                    passbook_no,
                    customer_name,
                    account_no,
                    bank_customer_id,
                    aadhaar_no,
                    address,
                    occupation,
                    opening_date,
                    nomination_registered,
                    branch_name,
                    branch_address,
                    branch_phone,
                    issue_date
                FROM customers
                WHERE customer_id = %s
                """,
                (customer_id,)
            )

            customer = cur.fetchone()

            cur.close()
            conn.close()

            return render_template(
                "edit_customer.html",
                customer=customer,
                error="Please fill all customer details."
            )

        try:

            cur.execute(
                """
                UPDATE customers
                SET
                    customer_name = %s,
                    account_no = %s,
                    bank_customer_id = %s,
                    aadhaar_no = %s,
                    address = %s,
                    updated_at = CURRENT_TIMESTAMP
                WHERE customer_id = %s
                """,
                (
                    customer_name,
                    account_no,
                    bank_customer_id,
                    aadhaar_no,
                    address,
                    customer_id
                )
            )

            conn.commit()

            cur.close()
            conn.close()

            return redirect(
                url_for(
                    "view_customer",
                    customer_id=customer_id
                )
            )

        except errors.UniqueViolation:

            conn.rollback()

            cur.execute(
                """
                SELECT
                    customer_id,
                    passbook_no,
                    customer_name,
                    account_no,
                    bank_customer_id,
                    aadhaar_no,
                    address,
                    occupation,
                    opening_date,
                    nomination_registered,
                    branch_name,
                    branch_address,
                    branch_phone,
                    issue_date
                FROM customers
                WHERE customer_id = %s
                """,
                (customer_id,)
            )

            customer = cur.fetchone()

            cur.close()
            conn.close()

            return render_template(
                "edit_customer.html",
                customer=customer,
                error="Account No. or Customer ID already exists."
            )

        except Exception:

            conn.rollback()

            cur.execute(
                """
                SELECT
                    customer_id,
                    passbook_no,
                    customer_name,
                    account_no,
                    bank_customer_id,
                    aadhaar_no,
                    address,
                    occupation,
                    opening_date,
                    nomination_registered,
                    branch_name,
                    branch_address,
                    branch_phone,
                    issue_date
                FROM customers
                WHERE customer_id = %s
                """,
                (customer_id,)
            )

            customer = cur.fetchone()

            cur.close()
            conn.close()

            return render_template(
                "edit_customer.html",
                customer=customer,
                error="Unable to update customer. Please try again."
            )

    cur.execute(
        """
        SELECT
            customer_id,
            passbook_no,
            customer_name,
            account_no,
            bank_customer_id,
            aadhaar_no,
            address,
            occupation,
            opening_date,
            nomination_registered,
            branch_name,
            branch_address,
            branch_phone,
            issue_date
        FROM customers
        WHERE customer_id = %s
        """,
        (customer_id,)
    )

    customer = cur.fetchone()

    cur.close()
    conn.close()

    if not customer:
        return redirect(url_for("customers"))

    return render_template(
        "edit_customer.html",
        customer=customer
    )


# =========================================================
# PRINT HISTORY
# =========================================================

@app.route("/print-history")
def print_history():

    if "user_id" not in session:
        return redirect(url_for("login"))

    conn = get_db_connection()
    cur = conn.cursor()

    cur.execute(
        """
        SELECT
            ph.print_id,
            ph.passbook_no,
            c.customer_name,
            c.account_no,
            c.bank_customer_id,
            ph.printed_at,
            ph.print_type
        FROM print_history ph
        JOIN customers c
            ON ph.customer_id = c.customer_id
        ORDER BY ph.printed_at DESC
        """
    )

    history = cur.fetchall()

    cur.close()
    conn.close()

    return render_template(
        "print_history.html",
        history=history
    )


# =========================================================
# LOGOUT
# =========================================================

@app.route("/logout")
def logout():

    session.clear()

    return redirect(url_for("login"))


# =========================================================
# RUN
# =========================================================

if __name__ == "__main__":
    app.run(debug=True)