import datetime

from flask_apscheduler import APScheduler

from functions import app, db, send_mail
from tomograph_db_models.models import Product, User

if app.config['UWSGI_IMPORT']:
    import uwsgi
    print('uwsgi imported\nmaster_pid: {}\nworker_id: {}'.format(uwsgi.masterpid(), uwsgi.worker_id()))
else:
    print('uwsgi not imported')


scheduler = APScheduler()
scheduler.init_app(app)
scheduler.start()


def send_mail_after_adding_product():
    DELTA_MINUTES = 10
    with app.app_context():
        products_crawled = (db.session.query(Product)
                            .filter(Product.is_send_email == False)
                            .filter(Product.crawl_finished_at > (datetime.datetime.now() -
                                                                 datetime.timedelta(minutes=DELTA_MINUTES)))
                            .all())
        for product in products_crawled:
            product.is_send_email = True
            db.session.merge(product)
            db.session.flush()
            db.session.commit()
            user = User.query.get(product.users_id)
            send_mail(user.email, "Labratfinder: add product.", 'Product "' + product.title + '" is added!')


scheduler.add_job(id='send_mail', func=send_mail_after_adding_product, trigger='interval', minutes=5)


def test_job():
    with app.app_context():
        app.logger.debug('Test job working')
    print('test job prints')


scheduler.add_job(id='test_job', func=test_job, trigger='interval', seconds=5)
