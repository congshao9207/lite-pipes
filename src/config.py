import os

DEBUG = True

version_info = "v1.3"
app_env = os.getenv("ENV", 'dev').lower()

STRATEGY_URL = os.getenv('STRATEGY_URL',
                         'http://192.168.1.36:8088/rest/S1Public')

EUREKA_SERVER = os.getenv('EUREKA_SERVER', 'http://192.168.1.27:8030/eureka/')


"""
通过环境变量配置不同部署环境的是数据库
"""

GEARS_DB = {
    'user': os.getenv('DB_USER', 'root'),
    'pw': os.getenv('DB_PW', ''),
    'host': os.getenv('DB_HOST', '192.168.2.26'),
    'port': os.getenv('DB_PORT', 3306),
    'db': os.getenv('DB_NAME', 'sunstreaker_test'),
}

# GEARS_DB = {
#     'user': os.getenv('DB_USER', 'saas_query'),
#     'pw': os.getenv('DB_PW', 'pu3r3rdAcH'),
#     'host': os.getenv('DB_HOST', 'rm-uf68ew210248h68kywo.mysql.rds.aliyuncs.com'),
#     'port': os.getenv('DB_PORT', 3306),
#     'db': os.getenv('DB_NAME', 'sunstreaker')
# }


# DEFENSOR_DB = {
#     'user': os.getenv('DB_USER', 'pd_query'),
#     'pw': os.getenv('DB_PW', '8dytjn3s'),
#     'host': os.getenv('DB_HOST', '172.18.40.11'),
#     'port': os.getenv('DB_PORT', 3360),
#     'db': os.getenv('DB_NAME', 'defensor'),
# }

DEFENSOR_DB = {
    'user': os.getenv('DB_USER_DEFENSOR', 'root'),
    'pw': os.getenv('DB_PW_DEFENSOR', 'magfin2021'),
    'host': os.getenv('DB_HOST_DEFENSOR', '192.168.2.21'),
    'port': os.getenv('DB_PORT_DEFENSOR', 3306),
    'db': os.getenv('DB_NAME_DEFENSOR', 'defensor_lpt_restore'),
}

# GEARS_DB = {
#     'user': os.getenv('DB_USER', 'root'),
#     'pw': os.getenv('DB_PW', ''),
#     'host': os.getenv('DB_HOST', '192.168.2.26'),
#     'port': os.getenv('DB_PORT', 3306),
#     'db': os.getenv('DB_NAME', 'sunstreaker_external'),
# }
