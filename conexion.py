from datetime import timedelta
import hashlib
import os
from random import randint
from flask import Flask, redirect, render_template, request, send_from_directory, session
import mysql.connector

app = Flask(__name__)
app.secret_key = str(randint(10000,99999))
app.config["PERMANENT_SESSION_LIFETIME"] = timedelta(seconds=300)
app.config['CARPETAU'] = os.path.join('uploads')
mi_db = mysql.connector.connect(host="localhost",
                                port=int(os.environ.get("TIENDA_DB_PORT", "3306")),
                                user="root",
                                password="",
                                database="tienda")
mi_cursor = mi_db.cursor()
