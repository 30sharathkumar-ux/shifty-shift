def test_hindi(client, account):
    h = account()

    def ask(q):
        return client.post(
            "/api/ask", headers=h, json={"text": q, "language": "Hindi"}
        ).json()

    assert "4100" in ask("मेरी कमाई कितनी है?")["reply"]
    assert "250" in ask("आय 35 प्रतिशत घट जाए")["reply"]
    assert ask("आज पेट्रोल पर 180 खर्च")["draft"]["label"] == "Fuel"
    assert "1300" in ask("किराया")["reply"]
