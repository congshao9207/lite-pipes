
### 一、LitePipes Input Parameter
```json
{
  "productCode": "产品编码",
  "reqNo": "xxxx",
  "queryData": {
    "name": "",
    "idno": "",
    "phone": ""
  }
   
}
```

###二、Usage

1. 到你的项目目录下运行 `pip install -r requirements.txt` 安装项目依赖的包

2. python代码写到app目录下

```bash
$ docker-compose up -d --no-recreate --scale app=5
```

3. 安装python test插件

`pip3 install pytest`