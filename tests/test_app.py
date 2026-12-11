from app import create_app
from models import db, User, Product

def test_inventory():
    app=create_app({'TESTING':True,'SQLALCHEMY_DATABASE_URI':'sqlite://','WTF_CSRF_ENABLED':False})
    with app.app_context():
        u=User(username='tester',role='admin'); u.set_password('testpassword'); db.session.add(u); db.session.commit()
    c=app.test_client()
    assert c.get('/').status_code==302
    assert c.post('/login',data={'username':'tester','password':'testpassword'}).status_code==302
    c.post('/products/save',data={'name':'Motor','sku':'M1','category':'Parts','price':'20','threshold':'5'})
    with app.app_context(): pid=Product.query.one().id
    c.post('/transactions',data={'product_id':pid,'quantity':10,'direction':'in'})
    c.post('/transactions',data={'product_id':pid,'quantity':11,'direction':'out'})
    with app.app_context(): assert db.session.get(Product,pid).quantity==10
    assert b'Motor' in c.get('/export').data
    assert c.get('/').status_code==200
