"""周口天然气集成的常量。"""

DOMAIN = "zktrq_gas"
CONF_ACCOUNT = "account"  # 表具编号 / f_userinfo_id / 微信 openid, 三种自动识别

# 选项: 常规轮询间隔与"上报后自动补拉"
CONF_UPDATE_INTERVAL_HOURS = "update_interval_hours"
CONF_CATCH_UP = "catch_up"
CONF_CATCH_UP_DELAY_MINUTES = "catch_up_delay_minutes"
DEFAULT_UPDATE_INTERVAL_HOURS = 6
DEFAULT_CATCH_UP = True
DEFAULT_CATCH_UP_DELAY_MINUTES = 30
CATCH_UP_RETRY_MINUTES = 30  # 补拉未取到数据时的重试间隔
CATCH_UP_RETRY_TOTAL = 4  # 重试次数上限

# 密钥内嵌于微信 H5 前端(JSFuck 混淆求值), 全站共用, 接口本身无鉴权
AES_KEY = b"OXuYieBb4eoIne^K"
BASE_URL = "http://zx.zktrq.com/weixin2/rs/"
REFERER = "http://zx.zktrq.com/weixin2/index.html?filiale=zhoukou"
