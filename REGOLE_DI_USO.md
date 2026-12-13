# Regole d'uso

Questo kit legge annunci di lavoro pubblici per uso personale. È stato controllato su robots.txt e termini d'uso dei siti delle banche, sulle regole di Anthropic e Google e sul quadro legale UE, Italia e UK (ottobre 2026). Non è una consulenza legale: se hai dubbi, chiedi a un professionista.

## Cosa fa già il kit, da solo
- Si **presenta in modo onesto** ai siti (User-Agent `ControlRoom/1.0`): non finge di essere un browser.
- Fa **due esecuzioni al giorno** (alle 09:00 e alle 17:00, scelta del proprietario dal 19/11/2026), con **2 secondi di pausa** tra le richieste (10 secondi sui siti tal.net, 5 su Susquehanna, come chiedono) e un **tetto di 200 richieste** per esecuzione.
- Se un sito risponde con un blocco (403/429) o un CAPTCHA, **si ferma**: nessun tentativo di aggirarlo.
- Legge **solo pagine pubbliche** dei siti ufficiali delle banche: niente login e niente aggregatori che bloccano i bot.
- I siti `*.tal.net` vietano i bot delle AI (ClaudeBot, GPTBot): **Claude non li apre mai**. Li legge solo lo script Python, che il loro robots.txt consente, con la pausa di 10 secondi richiesta. `morganstanley.tal.net` non viene mai aperto: i link li apri tu.
- Per ogni banca usa solo la piattaforma ufficiale e solo dove il robots.txt lo permette (verificato il 15/11/2026); alcuni siti rifiutano i programmi automatici (risposta 403): per quelli Claude usa solo i risultati di ricerca.
- Salva solo dati sulle offerte (titolo, sede, scadenza, link), **mai dati di persone**.
- La mail parte **dal tuo indirizzo e arriva solo al tuo indirizzo** (o al tuo alias `+controlroom`): lo script rifiuta qualsiasi altro destinatario.
- L'avviso iMessage va **solo al tuo numero** (impostato in `config/settings.json`) tramite l'app Messaggi del Mac; nessuno legge i tuoi messaggi.

## Cosa devi fare tu
1. **Usalo solo per te.** La tua Control Room resta privata. Non ripubblicare né girare a terzi gli elenchi di offerte: i termini di Goldman Sachs e Morgan Stanley consentono solo l'uso personale.
2. **Non andare oltre due ricerche al giorno** e non lanciare la ricerca a raffica "per prova".
3. **Le candidature le invii tu.** La Control Room non si candida mai. I dati devono essere veri e le risposte scritte da te.
4. **Zero AI nei test online, nei video-colloqui (HireVue) e nei colloqui.** J.P. Morgan e Goldman Sachs lo vietano espressamente.
5. **Usa il tuo account Claude e la tua email personale**, non quelli di lavoro o dell'università.
6. **J.P. Morgan:** i termini di jpmorgan.com vietano i robot. Il kit fa due richieste al giorno, ma è prudente attivare anche le **job alert ufficiali** sul loro sito careers.
7. Se ricevi una comunicazione da una banca o vedi blocchi ripetuti, **togli quella banca dai filtri** (stanza Ricerca) e controllala a mano.
