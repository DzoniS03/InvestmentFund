FROM python:3

WORKDIR /flask_application

COPY configuration.py ./configuration.py
COPY models.py ./models.py
COPY main.py ./main.py
COPY requirements.txt ./requirements.txt

RUN pip install -r ./requirements.txt

ENTRYPOINT [ "python", "main.py" ]
