# Earth Wings — PS5 / Quest Bridge (fase 0)

Obiettivo: continuare a utilizzare Earth Wings su Quest 3 / Quest 3S e valutare una modalità che sfrutti la PS5 come host di rendering. Questo ramo contiene un prototipo **solo di telemetria**, non un jailbreak e non un porting eseguibile sulla PS5.

## Stato verificato 23 dicembre 2026

- Progetto originale Unity 6000.6.0f1, Cesium 1.25.1, OpenXR 1.16.1, Android ARM64.
- Il client Unity campiona la posa XR di visore e due controller; invio disattivato per impostazione predefinita.
- Il ricevitore C++17 accetta due flussi distinti, controlla dimensione/versione/valori/ordine e conta i pacchetti. Non registra le posizioni su disco e non esegue comandi.
- Compilato e testato su Linux x86-64. Il percorso Winsock per Windows è predisposto ma non ancora compilato. Il client C# non è stato compilato né testato su Unity o sui visori fisici.
- Nessun codice PS5-specifico, rendering stereo, streaming video, simulazione multiplayer oppure modifica della console.
- Il supporto e la compatibilità di eventuali loader/grafica/encoder homebrew per il firmware 14.42 devono essere verificati separatamente. Nessuna installazione prevista prima dell'approvazione umana.

## Configurazione e test locale

Linux con compilatore C++17:

```sh
c++ -std=c++17 -O2 -Wall -Wextra -Wpedantic host/receiver.cpp -o receiver
python3 tests/test_receiver.py ./receiver
python3 tests/test_rate.py ./receiver
```

Windows, da terminale Developer Command Prompt con Visual Studio Build Tools:

```bat
cl /std:c++17 /EHsc /W4 /O2 host\receiver.cpp /Fe:receiver.exe ws2_32.lib
python tests/test_receiver.py receiver.exe
python tests/test_rate.py receiver.exe
```

Windows non ancora verificato. Il ricevitore funziona per 30 secondi come impostazione predefinita. Il test usa una porta temporanea locale e non contatta nessun altro dispositivo.

## Test futuro: due Quest reali, senza PS5

Solo su LAN privata fidata. Il protocollo di laboratorio non offre cifratura o autenticazione crittografica. Non pubblicare la porta sul router, non usare una rete ospiti/condivisa e non inviare pose quando non si desidera farlo. Il binding predefinito è esclusivamente localhost e il wildcard è rifiutato. L'allowlist IP non è un'autenticazione sicura.

1. Usare un progetto o una scena Unity di prova separata, non la scena generata da Earth Wings.
2. Copiare `quest/QuestPoseSender.cs` in Assets della copia. Configurare OpenXR e il permesso Internet Android; aggiungere il componente a un GameObject nella scena con un XR rig.
3. Impostare nel ricevitore l'IPv4 locale del PC di test e i due indirizzi locali dei visori:
   `receiver --bind <IP_PC> --peer1 <IP_QUEST3> --peer2 <IP_QUEST3S> --seconds 60`.
4. Configurare su ciascun visore la stessa porta (47779), l'indirizzo del PC, ID 1 oppure 2 e attivare `enableSending` volontariamente prima di attivare il componente.
5. Se necessario, consentire nel firewall del solo PC di test traffico UDP in ingresso sulla rete privata dai due IP dei visori. Nessun inoltro porte Internet.
6. Verificare che i contatori di entrambi i visori aumentino. Se il tracking non è valido, il relativo bit si azzera. Per non inviare dati quando l'app perde il focus, si ferma la trasmissione; per riprendere occorre riattivare il componente.

## Protocollo EWB1

Datagramma UDP di esattamente 104 byte, little endian, float IEEE-754 32 bit. Coordinate locali Unity XR (metri, quaternion x/y/z/w). Il server al momento valida e conta: non usa pose per rendering.

| Offset | Dati |
|---:|---|
| 0–3 | ASCII EWB1 |
| 4 | versione 1 |
| 5 | visore 1 o 2 |
| 6 | bit 0 visore, 1 mano sinistra, 2 mano destra: tracking valido |
| 7 | riservato, zero |
| 8–11 | sequenza uint32, wrap ammesso |
| 12–19 | tempo monotono client in ms, uint64 |
| 20–47 | visore: posizione xyz, rotazione xyzw |
| 48–75 | mano sinistra: posizione xyz, rotazione xyzw |
| 76–103 | mano destra: posizione xyz, rotazione xyzw |

Le pose non valide sono ignorate nel futuro renderer. L'orologio è relativo a ciascun client: non permette di misurare latenza one-way senza sincronizzazione. Il lock temporaneo (IP/porta) scade dopo due secondi senza pacchetti accettati. Non usare il protocollo di laboratorio per un sistema produttivo: sessioni autenticate, consenso, gestione esplicita di reconnect, input e scadenza tracking saranno implementati prima dell'uso reale.

## Piano tecnico e blocchi di avanzamento

1. **PC / Quest**: verificare due flussi di tracking reali, perdita di tracking, frequenza effettiva, jitter e riconnessione; aggiungere mapping input e sessioni autenticate prima di accettare comandi.
2. **PS5, dopo conferma esplicita**: valutare soltanto un metodo pubblico, confermato sul firmware esatto, con possibilità di ripristino documentata; verificare prima offline GTA VI digitale e backup dati. Fermarsi in caso di incertezza sulla reversibilità o sulle licenze. Un backup dati non permette di tornare a un firmware precedente. PSN non garantito con una console modificata. Nessuna modifica persistente o aggiornamento/downgrade senza conferma.
3. **Runtime nativo**: prova innocua su console (grafica/loop di rendering), accesso alla GPU, input e rete. Consultare solo SDK homebrew con condizioni di licenza note e verificarne l'effettivo supporto.
4. **Video VR**: testare rendering stereo, encoder hardware a bassa latenza, protocollo di trasporto, decoder Quest, sincronizzazione pose/immagini e misure frame-time/jitter/latency. Implementare prima un solo visore; due viste indipendenti richiedono un budget GPU/encoder misurato.
5. **Earth Wings**: conservare il progetto Quest originale; riutilizzare logica di volo, navigazione e check geografici. Cesium richiede binari nativi specifici: verificare compatibilità prima di scegliere un backend, eventualmente iniziare con il terreno sintetico. Valutare licenze, streaming e attribuzioni delle mappe.
6. **Modello estendibile**: separare simulazione, input, generazione immagini e networking per realizzare altri giochi. Se il test PS5 non è fattibile, mantenere Quest standalone e usare PCVR come alternativa.

Fonti tecniche:
- https://unity.com/solutions/playstation
- https://cesium.com/learn/cesium-unity/ref-doc/supported-platforms.html
- https://github.com/alvr-org/ALVR
- https://github.com/Rufidj/ps5link-sdk
- https://www.playstation.com/it-it/support/account/ps5-console-sharing-offline-play/
- https://www.playstation.com/it-it/support/hardware/back-up-ps5-data-USB/
- https://www.playstation.com/it-it/support/account/suspensions/
