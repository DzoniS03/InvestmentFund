FROM python:3

WORKDIR /flask_application

COPY configuration.py ./configuration.py
COPY common.py ./common.py
COPY blockchain.py ./blockchain.py
COPY contracts ./contracts
COPY main.py ./main.py
COPY requirements.txt ./requirements.txt

RUN pip install -r ./requirements.txt

ENTRYPOINT [ "python", "main.py" ]
