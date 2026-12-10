import time
from redis import Redis
from redis.exceptions import ResponseError
from app.config import REDIS_URL
from app.db import connection
r=Redis.from_url(REDIS_URL,decode_responses=True)
stream='notifications'; group='notification_workers'
while True:
    try:
        try: r.xgroup_create(stream,group,id='0',mkstream=True)
        except ResponseError as e:
            if 'BUSYGROUP' not in str(e): raise
        with connection() as c:
            for row in c.execute('SELECT DISTINCT change_id FROM notifications WHERE delivered_at IS NULL').fetchall():
                r.xadd(stream,{'change_id':str(row['change_id'])})
        claimed=r.xautoclaim(stream,group,'worker',1000,'0-0')[1]
        batches=[(stream,claimed)] if claimed else r.xreadgroup(group,'worker',{stream:'>'},block=1000,count=10)
        for _, messages in batches:
            for mid, fields in messages:
                with connection() as c:
                    with c.transaction():
                        c.execute('UPDATE notifications SET delivered_at=now() WHERE change_id=%s AND delivered_at IS NULL',(fields['change_id'],))
                r.xack(stream,group,mid)
    except Exception as e:
        print(type(e).__name__,flush=True);time.sleep(2)
