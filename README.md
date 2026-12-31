# Mr. Paralympia

Mr. Olympia je nejslavnější kulturistická soutěž, Schwarzenegger ji vyhrál sedmkrát. My máme problém s deseti kliky.
Tahle aplikace hlídá, jestli to vydržíme aspoň do jara: každý den o pět bodů víc, tři zaváhání a končíš.
Kdo zůstane poslední, je Mr. Paralympia.

## Jak to funguje

- Registrace e-mailem a heslem (s ověřením e-mailu a Cloudflare Turnstile proti botům) nebo přes Google.
  Každý nový účet musí schválit admin.
- E-maily (ověření adresy, nové heslo, schválení účtu, upozornění adminům) vypadají jako přihlašovací stránka:
  rám je `templates/emails/layout.html`, jednotlivé e-maily jsou v `templates/account/email/`. Ty od allauth
  přepisují jeho šablony pod stejnými jmény, vlastní posílá `accounts/emails.py`. Každý má i textovou verzi
  a odkazy v nich staví `SITE_URL` (bez něj `https://` a první z `DJANGO_ALLOWED_HOSTS`).
- Hráč se přihlásí do výzvy, zaplatí startovné přes QR Platbu a zapisovat může, až admin platbu potvrdí.
  Platební údaje se ukážou až po přihlášení do výzvy, aby nikdo neplatil bez něj.
- Denní minimum = `base_points + daily_increment × (den − 1)`. Během adaptace se nesplnění netrestá,
  potom je každý den pod minimem (i prázdný) strike. Den jde upravovat ještě `edit_days` dní,
  třetí strike vyřadí hráče, až se jeho den zamkne. Dny, které se zamkly dřív, než admin potvrdil platbu,
  se jako strike nepočítají.
- Před startem běží rozcvička: přihlásit se jde kdykoli předem a zaplacení hráči už zapisují (taky jen `edit_days`
  dní zpátky). Minimum zůstává na `first_day_minimum`, striky se nedávají, takže se vypadnout nedá. Tabulka ukazuje
  dny rozcvičky, ve kterých někdo něco zapsal nebo které jdou ještě upravit.
- Výzva končí, když zůstane jediný hráč. Když všichni zbývající vypadnou ve stejný den, dělí se o výhru.
- Striky, vyřazení ani konec se neukládají, počítají se ze záznamů při každém zobrazení
  (`challenges/standings.py`).
- Aktuální výzva je ta s nejpozdějším startem. Novou jde založit v Django adminu, až ta předchozí skončí
  (nebo když po konci přihlašování nemá aspoň dva zaplacené hráče, takže skončit nemůže).
- První výzvu (start 1. 1. 2027) zakládá datová migrace `challenges/migrations/0002_challenge_2027.py`.
  V produkci se start posunul na 1. 12. 2026, `0008_challenge_2027_starts_in_january.py` ho vrací na 1. 1. 2027
  a prosinec je rozcvička.
- Stránka `/exercises/` ukazuje u každého cviku aktuální výzvy, jak ho dělat, tipy pro začátečníky, lehčí varianty
  (ty se zapisují jako plný cvik) a jak se po něm protáhnout. Texty se upravují v Django adminu u cviku, jedna položka na řádek. Obrázek je
  `templates/challenges/figures/<key>.svg`; cvik bez klíče nebo bez obrázku se ukáže bez něj.
- Stránka `/stats/` (`challenges/stats.py`) ukazuje statistiky kteréhokoli hráče přes všechny výzvy včetně
  rozcviček: body, dny se záznamem, nejlepší den, nejdelší sérii, graf bodů po dnech, týdnech nebo měsících (podle
  délky období), cviky, výzvy s výsledkem a pořadí všech hráčů. Filtruje se podle hráče, výzvy, rozcvičky/výzvy,
  cviku a období. Stejný cvik z různých výzev se sčítá podle klíče, cvik bez klíče podle českého jména.
- WhatsApp skupina: odkaz na pozvánku se vyplní u výzvy v Django adminu (`whatsapp_group_url`) a na stránce pravidel
  ho uvidí každý, kdo se do výzvy přihlásil.
- Na `/users/` admin filtruje účty podle stavu, výzvy a preferovaného kontaktu, zaškrtne, komu chce psát, a napíše jim
  e-mail v jednoduchém editoru. Odejde v šabloně aplikace, každému zvlášť, s odpovědí na adresu admina. Z HTML editoru
  nechá server jen pár značek (`accounts/rich_text.py`). Posílá se rovnou v požadavku, proto má gunicorn delší timeout.
- Čeština je výchozí, angličtinu si uživatel přepne ručně. Jazyk prohlížeče se ignoruje.

## Statistiky e-mailem

Hráči dostávají e-mailem svoje statistiky za uplynulý měsíc, čtvrtletí nebo rok (`newsletters/`). Které chtějí,
si vyberou v profilu (výchozí je měsíční a roční), a každý e-mail jde jedním klikem odhlásit, i přes
`List-Unsubscribe`. Odchází první den po skončení období od 7:00 a ještě týden poté, každý jednou (`SentNewsletter`).
Na Nový rok přijde jen ten největší a za období bez jediného záznamu nepřijde nic.

Posílá je příkaz `send_newsletters`, který na dropletu spouští cron každou hodinu (`crontab -e`):

```
5 * * * * cd /srv/mr_paralympia && docker compose exec -T web python manage.py send_newsletters >> /var/log/mr-paralympia-newsletters.log 2>&1
```

Do logu se zapíše každý odeslaný e-mail a každá chyba.

Na zkoušku pošle jeden e-mail komukoli, bez ohledu na nastavení hráče a na to, jestli už odešel:
`docker compose exec web python manage.py send_newsletters --user hrac@example.cz --kind month --to ja@example.cz`
(`--kind` je `month`, `quarter` nebo `year`, `--date` libovolný den v období, výchozí je to poslední).

### Po vyřazení

Kdo vypadne, dostane jednou e-mail s tím, čeho ve výzvě dosáhl (`newsletters/elimination.py`): body, dny se splněným
minimem, nejlepší den, nejdelší sérii, graf, cviky, medaile a místo v tabulce. Odchází od 7:00 ráno poté, co se zamkne
den posledního striku, protože do té doby jde ještě opravit, a zkouší se týden (`Participant.elimination_emailed_at`).
Odhlásit nejde, je to výsledek výzvy.

Posílá ho příkaz `award_medals` hned po rozdání medailí (viz níž). Medaile za vyřazení jsou tak už v něm a samostatný
e-mail o nich ten den nepřijde.

## Medaile

Hráči dostávají medaile (`medals/`): kovové za poctivou práci, bramborové za vychytralost, razítka za jednu konkrétní
událost a dvě za konec výzvy. Kovové a bramborové mají až osm stupňů. Seznam všech vidí jen admini na `/medals/`, i s
tím, kolik hráčů kterou má a kdo to je; hráč se o medaili dozví, až ji dostane. Medaile hráče ukazuje jeho profil
`/players/<id>/` (klik na jméno v tabulce) a kartička, která se v tabulce objeví po najetí na jméno.

- `catalog.py` má názvy, prahy a vtipy v obou jazycích (vtipy nejsou v `locale/`, protože angličtina má vlastní),
  `rules.py` má pro každou medaili jednu funkci, která ji ze záznamů spočítá.
- Počítají se jen dny výzvy, bez rozcvičky, a vyřazenému hráči jen dny do vyřazení. Kov se dává druhý den ráno,
  brambory a vyřazení až po zamčení dne, protože do té doby jde strike ještě spravit.
- Udělené medaile se na rozdíl od striků ukládají (`Award`), takže pozdější úprava záznamů žádnou nevezme.
- Každá nová medaile hráči vyskočí v okně, jakmile otevře web. Dokud okno nezavře (nebo si neotevře vlastní
  `/players/<id>/`), ukáže se znovu; pak se uloží `Award.seen_at` a už se neobjeví na žádném zařízení.
- E-mail chodí od třetího stupně výš, za razítka, za konec výzvy a za úplně první medaili. Nižší stupně jen vyskočí
  na webu a zmíní je příští e-mail. Hráč si e-maily vypne v profilu nebo odkazem v e-mailu.
- V Django adminu jde medaili odebrat (`is_revoked` u `Award`; smazaná by se druhý den vrátila) a hráče ušetřit
  brambor, třeba když je nemocný (`gets_potato_medals` u `Participant`).
- Obrázky v `static/medals` kreslí z `art.py` příkaz `python manage.py draw_medals`. Spouští se na vlastním počítači
  s Chromem po každé změně kresby nebo stupňů; PNG jsou v gitu, protože SVG e-mailové programy neukážou.

Rozdává je příkaz `award_medals`, který na dropletu spouští cron každou hodinu (`crontab -e`). Před 7:00 nedělá nic
a každý hráč dostane nové medaile nejvýš jednou denně. Vynechaná hodina nebo den se doženou:

```
10 * * * * cd /srv/mr_paralympia && docker compose exec -T web python manage.py award_medals >> /var/log/mr-paralympia-medals.log 2>&1
```

## API pro Čárky

Čárky (aplikace na sledování návyků) si přes `/api/sync/` (`challenges/api.py`) každou minutu vyměňují
s Mr. Paralympia záznamy cviků oběma směry. Hráče párují podle e-mailu (na velikosti písmen nezáleží), cviky podle
klíče (`key`, třeba `pushups`), který se nastavuje u cviků výzvy v Django adminu. Cviky bez klíče se nesynchronizují.
Každý požadavek nese hlavičku `Authorization: Bearer <SYNC_TOKEN>`; stejná hodnota patří do `.env` Čárek jako
`PARALYMPIA_SYNC_TOKEN`. Bez `SYNC_TOKEN` je API vypnuté a vrací 404.

- `GET /api/sync/?from=RRRR-MM-DD` vrátí dnešní datum, pravidla aktuální výzvy (`challenge`: start, konec,
  první den, který jde ještě upravit `open_from` (během rozcvičky i před startem), počet dní na úpravy, minimum a cviky s jednotkou, body za jednotku a `whole_points`, tedy jestli se body cviku za den zaokrouhlují dolů na celé;
  bez výzvy `null`), e-maily schválených uživatelů, zaplacené hráče a jejich záznamy od `from` (bez něj
  od `open_from`) do dneška. Podle pravidel Čárky hráčům počítají body a zamykají dny.
- `POST /api/sync/` s `{"entries": [{"email", "exercise", "date", "amount"}]}` uloží záznamy stejně jako formulář dne
  (0 záznam smaže) a ke každému vrátí `saved`, `locked` (den je zamčený, ještě nenastal nebo výzva skončila),
  nebo `invalid`.

## Lokální vývoj

Potřebuješ Python 3.13 a `gettext` (kvůli překladům).

```bash
python -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
export DJANGO_DEBUG=1
python manage.py compilemessages
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Bez `POSTGRES_DB` běží na SQLite, bez `EMAIL_HOST_USER` se e-maily vypisují do konzole
a bez obou klíčů `TURNSTILE_SITE_KEY` a `TURNSTILE_SECRET_KEY` se ochrana proti botům přeskočí
(vyplněný jen jeden z nich aplikace odmítne).

Po změně textů:

```bash
python manage.py makemessages -l cs -l en --ignore='*/migrations/*'
python manage.py compilemessages
```

## Nasazení na DigitalOcean

Droplet sdílí víc webů (třeba i Střediskový zpěvník), takže porty 80 a 443 drží jeden společný Caddy.
Ten pro každou subdoménu sám získá a obnovuje HTTPS certifikát a požadavky pošle dál. Tahle aplikace
poslouchá jen na `127.0.0.1:8001`, kde Caddy z `docker-compose.yml` servíruje nahrané fotky a zbytek
předává Djangu.

1. U domény nastav A záznam subdomény na IP dropletu.
2. Na dropletu (s Dockerem):

   ```bash
   git clone https://github.com/mat3sj/mr_paralympia.git /srv/mr_paralympia
   cd /srv/mr_paralympia
   cp .env.example .env   # a vyplň
   docker compose up -d --build
   docker compose exec web python manage.py createsuperuser
   ```

3. Společný Caddy stačí na dropletu založit jednou, v `/srv/edge`. `docker-compose.yml`:

   ```yaml
   services:
     caddy:
       image: caddy:2
       restart: unless-stopped
       network_mode: host   # aby viděl na 127.0.0.1:8001 a další weby
       volumes:
         - ./Caddyfile:/etc/caddy/Caddyfile:ro
         - data:/data
         - config:/config
   volumes:
     data:
     config:
   ```

   a `Caddyfile` s blokem pro každý web:

   ```
   paralympia.example.cz {
   	reverse_proxy 127.0.0.1:8001
   }
   ```

   Spustí se přes `docker compose up -d`, po úpravě `Caddyfile` stačí `docker compose restart caddy`.
4. E-maily jdou přes Brevo na portu 2525, protože DigitalOcean blokuje obvyklé SMTP porty. V Brevu ověř
   doménu odesílatele (DNS záznamy, které Brevo ukáže, včetně DMARC), vygeneruj SMTP klíč a do `.env` vyplň
   `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD` a `EMAIL_FROM`. Zkouška:
   `docker compose exec web python manage.py sendtestemail --admins`.
5. Aktualizace: `git pull && docker compose up -d --build`. Když se změnil `Caddyfile` v repu,
   ještě `docker compose restart caddy`.
6. Záloha databáze každou noc (`crontab -e`):

   ```
   0 3 * * * cd /srv/mr_paralympia && docker compose exec -T db pg_dump -U paralympia paralympia | gzip > /srv/backups/paralympia-$(date +\%F).sql.gz
   ```

## Ikona

Favicon je emoji 💪 z [Noto Emoji](https://github.com/googlefonts/noto-emoji) od Googlu pod licencí
[Apache 2.0](https://www.apache.org/licenses/LICENSE-2.0). Soubory v `static/icons` z něj vznikly
převedením do ICO a PNG, ikona pro plochu iPhonu má navíc fialové pozadí postranního panelu.
