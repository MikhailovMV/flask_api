FROM tiangolo/uwsgi-nginx-flask:python3.7

COPY . /app
COPY ./app.py /app/main.py

WORKDIR /app

RUN pip3 install -r requirements.txt

