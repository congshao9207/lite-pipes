# @Time : 6/9/22 3:30 PM 
# @Author : lixiaobo
# @File : app_test.py 
# @Software: PyCharm
import json
from pprint import pprint

from file_utils.files import resource_content


def _post(client, res_file, url_suffix):
    req_msg = resource_content(res_file)
    req_json = json.loads(req_msg)
    resp = client.post(url_suffix, json=req_json)
    status_code = resp.status_code
    print("status_code:", status_code)
    print("resp:\n", json.dumps(resp.get_json()))
    assert status_code == 200


def test_hand_shake(client):
    _post(client, "hand_shake_01.json", "/biz-types")


def test_strategy(client):
    _post(client, "strategy_01.json", "/strategy")


def test_strategy_normal(client):
    _post(client, "strategy_02.json", "/strategy")


def test_intercept_strategy(client):
    _post(client, "strategy_03.json", "/strategy")

def test_intercept_strategy(client):
    _post(client, "strategy_04.json", "/strategy")

def test_transfer_data(client):
    _post(client, "transfer_data.json", "/transfer_data")
