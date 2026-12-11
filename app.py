import os, secrets, csv, io
from decimal import Decimal, InvalidOperation
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, flash, abort, Response
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from flask_wtf.csrf import CSRFProtect
from models import db, User, Supplier, Product, Movement

def create_app(config=None):
    app = Flask(__name__)
    app.config.update(SECRET_KEY=os.getenv('SECRET_KEY') or secrets.token_hex(32), SQLALCHEMY_DATABASE_URI='sqlite:///inventory.db', SQLALCHEMY_TRACK_MODIFICATIONS=False)
    if config: app.config.update(config)
    db.init_app(app)
    CSRFProtect(app)
    lm = LoginManager(app)
    lm.login_view = 'login'
    @lm.user_loader
    def load_user(uid): return db.session.get(User, int(uid))
    def admin(fn):
        @wraps(fn)
        @login_required
        def wrapped(*a, **kw):
            if current_user.role != 'admin': abort(403)
            return fn(*a, **kw)
        return wrapped
    @app.cli.command('init-demo')
    def init_demo():
        for name, role in [('admin','admin'),('employee','employee')]:
            if not User.query.filter_by(username=name).first():
                u=User(username=name, role=role); u.set_password('Inventory123!'); db.session.add(u)
        if not Supplier.query.first():
            s=Supplier(name='Demo Industrial Supply',email='sales@example.com'); db.session.add(s); db.session.flush()
            for name,sku,cat,price,qty in [('Industrial Motor','M100','Mechanical',250,24),('Control Sensor','S200','Electronics',45,3),('Safety Gloves','G300','Safety',12,150),('Circuit Board','C400','Electronics',85,5)]:
                db.session.add(Product(name=name,sku=sku,category=cat,price=price,quantity=qty,threshold=10,supplier_id=s.id))
        db.session.commit(); print('Demo accounts and sample inventory ready.')
    @app.route('/login',methods=['GET','POST'])
    def login():
        if request.method=='POST':
            u=User.query.filter_by(username=request.form.get('username','')).first()
            if u and u.check_password(request.form.get('password','')): login_user(u); return redirect(url_for('dashboard'))
            flash('Invalid username or password.')
        return render_template('login.html')
    @app.post('/logout')
    @login_required
    def logout(): logout_user(); return redirect(url_for('login'))
    @app.get('/')
    @login_required
    def dashboard():
        items=Product.query.order_by(Product.name).all(); cats={}
        for p in items: cats[p.category]=cats.get(p.category,0)+p.quantity
        return render_template('dashboard.html',items=items,value=sum(p.price*p.quantity for p in items),low=sum(p.quantity<=p.threshold for p in items),supplier_count=Supplier.query.count(),cats=cats)
    @app.get('/products')
    @login_required
    def products():
        q=request.args.get('q','').strip(); query=Product.query
        if q: query=query.filter(db.or_(Product.name.ilike('%'+q+'%'),Product.sku.ilike('%'+q+'%')))
        return render_template('products.html',items=query.order_by(Product.name).all(),suppliers=Supplier.query.all(),q=q,edit=None)
    @app.get('/products/<int:pid>/edit')
    @admin
    def edit_product(pid): return render_template('products.html',items=Product.query.all(),suppliers=Supplier.query.all(),q='',edit=db.get_or_404(Product,pid))
    @app.post('/products/save')
    @admin
    def save_product():
        pid=request.form.get('id',type=int); p=db.get_or_404(Product,pid) if pid else Product(quantity=0)
        try:
            name=request.form['name'].strip(); sku=request.form['sku'].strip(); cat=request.form['category'].strip(); price=Decimal(request.form['price']); threshold=int(request.form['threshold']); sid=request.form.get('supplier_id',type=int)
            if not name or not sku or not cat or len(name)>100 or len(sku)>40 or len(cat)>80 or not price.is_finite() or not 0<=price<=9999999999 or threshold<0 or threshold>1000000000 or (sid and not db.session.get(Supplier,sid)): raise ValueError()
            other=Product.query.filter_by(sku=sku).first()
            if other and other.id!=pid: raise ValueError()
        except (ValueError,InvalidOperation,KeyError): flash('Invalid product details or duplicate SKU.'); return redirect(url_for('products'))
        p.name=name; p.sku=sku; p.category=cat; p.price=price; p.threshold=threshold; p.supplier_id=sid; db.session.add(p); db.session.commit(); flash('Product saved.'); return redirect(url_for('products'))
    @app.post('/products/<int:pid>/delete')
    @admin
    def delete_product(pid):
        p=db.get_or_404(Product,pid)
        if p.quantity: flash('Remove remaining stock before deleting.'); return redirect(url_for('products'))
        db.session.delete(p); db.session.commit(); return redirect(url_for('products'))
    @app.route('/suppliers',methods=['GET','POST'])
    @login_required
    def suppliers():
        if request.method=='POST':
            if current_user.role!='admin': abort(403)
            name=request.form.get('name','').strip(); email=request.form.get('email','').strip()
            if name and len(name)<=100 and '@' in email and len(email)<=120: db.session.add(Supplier(name=name,email=email)); db.session.commit(); flash('Supplier added.')
            else: flash('Invalid supplier details.')
            return redirect(url_for('suppliers'))
        return render_template('suppliers.html',items=Supplier.query.all())
    @app.route('/transactions',methods=['GET','POST'])
    @login_required
    def transactions():
        if request.method=='POST':
            pid=request.form.get('product_id',type=int); qty=request.form.get('quantity',type=int); direction=request.form.get('direction')
            if not pid or not qty or not 0<qty<=1000000 or direction not in ('in','out'): flash('Invalid transaction.'); return redirect(url_for('transactions'))
            p=db.get_or_404(Product,pid); delta=qty if direction=='in' else -qty
            changed=Product.query.filter(Product.id==pid,Product.quantity+delta>=0,Product.quantity+delta<=1000000000).update({Product.quantity:Product.quantity+delta},synchronize_session=False)
            if not changed: db.session.rollback(); flash('Insufficient stock or stock limit exceeded.'); return redirect(url_for('transactions'))
            db.session.add(Movement(product_name=p.name,sku=p.sku,delta=delta,actor=current_user.username)); db.session.commit(); flash('Stock updated.'); return redirect(url_for('transactions'))
        return render_template('transactions.html',items=Product.query.all(),history=Movement.query.order_by(Movement.id.desc()).all())
    @app.get('/export')
    @login_required
    def export():
        out=io.StringIO(); w=csv.writer(out); w.writerow(['SKU','Name','Category','Quantity','Unit price','Value'])
        def safe(s): return "'"+s if s.lstrip().startswith(('=','+','-','@')) or s.startswith(('\t','\r','\n')) else s
        for p in Product.query.all(): w.writerow([safe(p.sku),safe(p.name),safe(p.category),p.quantity,p.price,p.price*p.quantity])
        return Response(out.getvalue(),mimetype='text/csv',headers={'Content-Disposition':'attachment; filename=inventory.csv'})
    with app.app_context(): db.create_all()
    return app
app=create_app()
if __name__=='__main__': app.run()
