"""周口天然气集成的常量。"""

DOMAIN = "zktrq_gas"
CONF_USERINFO_ID = "userinfo_id"

# 密钥内嵌于微信 H5 前端(JSFuck 混淆求值), 全站共用, 接口本身无鉴权
AES_KEY = b"OXuYieBb4eoIne^K"
BASE_URL = "http://zx.zktrq.com/weixin2/rs/"
REFERER = "http://zx.zktrq.com/weixin2/index.html?filiale=zhoukou"
