import os
from flask_script import Manager
from flask_migrate import Migrate, MigrateCommand
from app import app
from tomograph_db_models import db, models

app.config.from_object(os.environ.get('APP_SETTINGS', 'config.DevelopmentConfig'))

migrate = Migrate(app, db)
manager = Manager(app)

manager.add_command('db', MigrateCommand)

if __name__ == '__main__':
    manager.run()
