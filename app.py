from flask import Flask, render_template, request, redirect, url_for, jsonify, flash
from flask import session
import pyodbc
from datetime import datetime

app = Flask(__name__, template_folder='templates')
app.secret_key = 'your_secret_key_here'  # Required for flash messages

# New function to execute stored procedures
def execute_procedure(proc_name, params=None):
    conn = get_db_connection()
    if not conn:
        return None
        
    cursor = conn.cursor()
    if params:
        cursor.execute(f"EXEC {proc_name} {','.join(['?']*len(params))}", params)
    else:
        cursor.execute(f"EXEC {proc_name}")
        
    if cursor.description:  # If it returns results
        columns = [column[0] for column in cursor.description]
        results = [dict(zip(columns, row)) for row in cursor.fetchall()]
    else:
        results = None
        
    conn.commit()
    conn.close()
    return results
        
# Database configuration - try multiple connection options
DB_CONFIG = [
    {
        'server': 'VICTUS15',
        'database': 'product',
        'trusted_connection': 'yes',
        'driver': '{ODBC Driver 17 for SQL Server}',
        'timeout': 30
    },
    {
        'server': 'VICTUS15,1433',
        'database': 'product',
        'trusted_connection': 'yes',
        'driver': '{ODBC Driver 17 for SQL Server}',
        'timeout': 30
    },
    {
        'server': 'localhost\\SQLEXPRESS',
        'database': 'product',
        'trusted_connection': 'yes',
        'driver': '{ODBC Driver 17 for SQL Server}',
        'timeout': 30
    }
]

def get_db_connection():
    for config in DB_CONFIG:
        try:
            conn_str = f"DRIVER={config['driver']};SERVER={config['server']};DATABASE={config['database']};Trusted_Connection={config['trusted_connection']}"
            conn = pyodbc.connect(conn_str)
            print(f"Successfully connected using: {config['server']}")
            return conn
        except Exception as e:
            print(f"Connection failed for {config['server']}: {e}")
    return None

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/products', methods=['GET', 'POST'])
def view_products():
    conn = get_db_connection()
    if not conn:
        return "Database connection failed", 500
    
    if request.method == 'POST':
        try:
            product_name = request.form['product_name']
            price = float(request.form['price'])
            cursor = conn.cursor()
            employee_id = request.form['employee_id']
            
            product_id = request.form['product_id']
            customer_ssno = request.form.get('customer_ssno', None)
            
            cursor.execute("""\
                INSERT INTO Product1 (ProductID, ProductName, Price, EmployeeIDToProduct, CustomerSSNOToProduct) \
                VALUES (?, ?, ?, ?, ?)\
                """, (product_id, product_name, price, employee_id, customer_ssno))
            conn.commit()
            flash('Product added successfully!', 'success')
        except Exception as e:
            conn.rollback()
            flash(f'Error: {str(e)}', 'danger')
        finally:
            conn.close()
        return redirect(url_for('view_products'))
    
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM Product1")
    products = cursor.fetchall()
    
    cursor.execute("SELECT e.EmployeeID, p.FirstName, p.LastName FROM Person p JOIN Employee e ON p.SSNO = e.EmployeeSSNO")
    employees = cursor.fetchall()
    
    conn.close()
    return render_template('products.html', products=products, employees=employees)

@app.route('/add_product', methods=['POST'])
def add_product():
    return view_products()  # Reuse the same logic
        
@app.route('/products/expensive')
def view_expensive_products():
    conn = get_db_connection()
    if not conn:
        return "Database connection failed", 500
    
    cursor = conn.cursor()
    cursor.execute("""
        SELECT p.FirstName, p.LastName
        FROM Person p
        WHERE p.SSNO IN (
            SELECT CustomerSSNO
            FROM Customer
            WHERE SSNO IN (
                SELECT CustomerSSNOToProduct 
                FROM Product1
                WHERE Price > 150
            )
        )
    """)
    customers = cursor.fetchall()
    conn.close()
    
    return render_template('expensive_products.html', customers=customers)

@app.route('/products/out_of_stock')
def view_out_of_stock():
    conn = get_db_connection()
    if not conn:
        return "Database connection failed", 500
    
    cursor = conn.cursor()
    cursor.execute("""
        SELECT ProductID, ProductName
        FROM Product1
        WHERE ProductID NOT IN (
            SELECT ProductIDToProductStock
            FROM ProductStock
            WHERE StoreNoToProductStock = 1
        )
    """)
    products = cursor.fetchall()
    conn.close()
    
    return render_template('out_of_stock.html', products=products)

@app.route('/customers')
def view_customers():
    conn = get_db_connection()
    if not conn:
        return "Database connection failed", 500
    
    cursor = conn.cursor()
    cursor.execute("""
        SELECT p.SSNO, p.FirstName, p.LastName, p.DOB, p.Gender
        FROM Person p
        JOIN Customer c ON p.SSNO = c.CustomerSSNO
    """)
    customers = cursor.fetchall()
    conn.close()
    
    return render_template('customers.html', customers=customers)

@app.route('/employees')
def view_employees():
    conn = get_db_connection()
    if not conn:
        return "Database connection failed", 500
    
    cursor = conn.cursor()
    cursor.execute("""
        SELECT p.SSNO, p.FirstName, p.LastName, p.DOB, p.Gender,
               e.EmployeeID, e.EmployeeSalary, e.JobTitle
        FROM Person p
        JOIN Employee e ON p.SSNO = e.EmployeeSSNO
    """)
    employees = cursor.fetchall()
    conn.close()
    
    return render_template('employees.html', employees=employees)

# New endpoint for product availability
@app.route('/products/availability')
def view_product_availability():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM vw_ProductAvailability")
    products = cursor.fetchall()
    conn.close()
    return render_template('product_availability.html', products=products)

# New endpoint for inventory management
@app.route('/inventory/update', methods=['GET', 'POST'])
def update_inventory():
    if request.method == 'POST':
        product_id = request.form['product_id']
        quantity = request.form['quantity']
        try:
            # First verify the product exists
            conn = get_db_connection()
            cursor = conn.cursor()
            cursor.execute("SELECT 1 FROM Product1 WHERE ProductID = ?", product_id)
            if not cursor.fetchone():
                flash('Product ID does not exist', 'danger')
                return redirect(url_for('update_inventory'))
            
            # Execute the update
            result = execute_procedure('sp_UpdateInventory', [product_id, quantity])
            
            # Verify the update
            cursor.execute("SELECT StockNumber FROM ProductStock WHERE ProductIDToProductStock = ?", product_id)
            updated_stock = cursor.fetchone()
            
            if result is None:
                flash(f'Inventory updated successfully. New stock: {updated_stock[0]}', 'success')
            elif result and len(result) > 0:
                flash(f'Inventory updated: {result[0].get("Result", "Success")}. New stock: {updated_stock[0]}', 'success')
            else:
                flash(f'Inventory updated successfully. New stock: {updated_stock[0]}', 'success')
                
            return redirect(url_for('update_inventory'))
            
        except Exception as e:
            flash(f'Error updating inventory: {str(e)}', 'danger')
    return render_template('inventory_form.html')

# New endpoint for category filtering
@app.route('/products/category/<category_name>')
def view_products_by_category(category_name):
    results = execute_procedure('sp_GetProductsByCategory', [category_name])
    return render_template('products_by_category.html', 
                         products=results, 
                         category=category_name)

# New endpoint for employee salary management
@app.route('/employees/salary', methods=['GET', 'POST'])
def update_employee_salary():
    if request.method == 'POST':
        emp_id = request.form['emp_id']
        new_salary = request.form['new_salary']
        result = execute_procedure('sp_UpdateEmployeeSalary', [emp_id, new_salary])
        return render_template('salary_result.html', result=result)
    return render_template('salary_form.html')

if __name__ == '__main__':
    app.run(debug=True)
