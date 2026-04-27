import importlib
import time

from flask import Flask, request, jsonify
from flask_sqlalchemy import SQLAlchemy
from py_eureka_client import eureka_client
from werkzeug.exceptions import HTTPException

from config import EUREKA_SERVER, version_info, GEARS_DB
from exceptions import APIException, ServerException
from logger.logger_util import LoggerUtil
from product.generate import Generate

logger = LoggerUtil().logger(__name__)

app = Flask(__name__)
start_time = time.localtime()

logger.info("init eureka client...")
logger.info("EUREKA_SERVER:%s", EUREKA_SERVER)
eureka_client.init(eureka_server=EUREKA_SERVER,
                   app_name="LITE-PIPES",
                   instance_port=8013)
logger.info("eureka client started. center: %s", EUREKA_SERVER)


@app.route("/biz-types", methods=['POST'])
def shake_hand():
    """
    根据productCode调用对应的handler处理业务
    :return:
    """
    json_data = request.get_json()
    biz_product_code = json_data.get('bizProductCode')
    handler = _get_product_handler(biz_product_code)
    handler.sql_db = sql_db()

    resp = handler.shake_hand(json_data)
    return jsonify(resp)


@app.route("/strategy", methods=['POST'])
def strategy():
    logger.info("strategy begin...")
    json_data = request.get_json()
    logger.info("strategy param:%s", json_data)
    strategy_param = json_data.get('strategyParam')
    biz_product_code = strategy_param.get('bizProductCode')
    handler = _get_product_handler(biz_product_code)
    handler.sql_db = sql_db()

    resp = handler.call_strategy(json_data)
    return jsonify(resp)

@app.route("/transfer_data", methods=['POST'])
def transfer_data():
    logger.info("strategy begin...")
    json_data = request.get_json()
    logger.info("strategy param:%s", json_data)
    strategy_param = json_data.get('strategyParam')
    product_code = strategy_param.get('productCode')
    biz_product_code = strategy_param.get('bizProductCode')
    handler = _get_product_handler(product_code,biz_product_code)
    handler.sql_db = sql_db()

    resp = handler.call_strategy(json_data)
    return jsonify(resp)

@app.route("/health", methods=['GET'])
@app.route("/", methods=['GET'])
def info():
    return jsonify({
        "SysName": "LitePipes",
        "Version": version_info,
        "StartTime": time.strftime("%Y-%m-%d %H:%M:%S", start_time)
    })


@app.errorhandler(Exception)
def flask_global_exception_handler(e):
    # 判断异常是不是APIException
    if isinstance(e, APIException):
        return e
    # 判断异常是不是HTTPException
    if isinstance(e, HTTPException):
        error = APIException()
        error.code = e.code
        error.description = e.description
        return error
    # 异常肯定是Exception
    from flask import current_app
    # 如果是调试模式,则返回e的具体异常信息。否则返回json格式的ServerException对象！
    if current_app.config["DEBUG"]:
        return e
    return ServerException()


def _get_product_handler(product_code,biz_product_code=None) -> Generate:
    model = None
    try:
        model = importlib.import_module("product.p" + str(product_code))
    except ModuleNotFoundError as err1:
        try:
            model = importlib.import_module("product.P"+ str(product_code)+"."+str(biz_product_code)+".p"+ str(product_code))
        except ModuleNotFoundError as err:
            logger.error(str(err))
            return Generate()
    try:
        api_class = getattr(model, "P" + str(product_code))
        api_instance = api_class()
        return api_instance
    except ModuleNotFoundError as err:
        logger.error(str(err))
        return Generate()


def sql_db():
    db_url = 'mysql+pymysql://%(user)s:%(pw)s@%(host)s:%(port)s/%(db)s' % GEARS_DB
    app.config['SQLALCHEMY_DATABASE_URI'] = db_url
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
    app.config['SQLALCHEMY_ECHO'] = False
    db = SQLAlchemy(app)
    return db


if __name__ == '__main__':
    logger.info('starting LitePipes...')
    app.run(host='0.0.0.0', port=8013)
    logger.info('LitePipes started.')
