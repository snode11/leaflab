import pytest

@pytest.mark.parametrize('name',['guidance.mjs','guidance-view.mjs','guidance-demo-stats.mjs','guidance.css','demo-journey.mjs','demo-journey.css'])
def test_guided_review_static_routes(name):
    from leaflab.app.server import STATIC
    assert STATIC.get('/'+name)==name


def test_saved_guidance_routes_are_authenticated_read_only(tmp_path):
    from test_app_server import running,request,login
    import json
    with running(tmp_path) as (server,store):
        assert request(server,'/api/guidance/report')[0]==401
        cookie=login(server)
        status,_,body=request(server,'/api/guidance/report',cookie=cookie)
        assert status==200 and json.loads(body)['status']=='not_trained_or_admitted'
        assert request(server,'/api/guidance/report','POST',{},cookie=cookie)[0]==405
        assert request(server,'/api/guidance/images/../secret',cookie=cookie)[0] in (400,404)
