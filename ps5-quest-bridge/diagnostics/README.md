# Monitor Quest per Windows

Il monitor è una diagnostica di sola ricezione, compatibile con il protocollo EWB1 del prototipo C++ e con il client Unity QuestPoseSender.

## Utilizzo

Da una copia locale del ramo `ps5-quest-bridge`, eseguire:

```bat
python ps5-quest-bridge\diagnostics\quest_monitor.py --self-test
python ps5-quest-bridge\diagnostics\quest_monitor.py
```

Richiede Python 3.10+ con Tkinter, nessun pacchetto Python esterno. Il self-test non apre socket e non scrive file. L'interfaccia apre il ricevitore UDP soltanto dopo aver premuto Avvia ricevitore e confermato. All'avvio sono impostati indirizzi loopback. Per i visori reali inserire l'IP privato specifico del PC e ciascun IP privato dei due Quest; usare la stessa porta nel client Unity. Gli ID sono 1 (Quest 3) e 2 (Quest 3S). Se Windows chiede accesso alla rete, limitarlo alla LAN privata e ai dispositivi di test; non inoltrare porte Internet.

## Interpretazione

- Connesso: un pacchetto valido è arrivato negli ultimi due secondi.
- Hz: pacchetti accettati nei due secondi precedenti, stima locale; sale gradualmente nei primi due secondi.
- Testa/SX/DX: presenza dei relativi bit di tracking validi. Si azzerano quando il flusso scade.
- Ricevuti, Gap seq. e Scartati: contatori di sessione. Gap indica intervalli nella sequenza osservata, non prova una perdita a livello di rete; il contatore non viene corretto retroattivamente per pacchetti tardivi.
- Pacchetti malformati: numero di datagrammi con formato non valido.

Nessun dato viene conservato su disco. Gli indirizzi sono configurati manualmente, non viene effettuata alcuna scansione di rete e il monitor non invia pacchetti alla console. L'allowlist privata e i controlli di endpoint sono una misura di laboratorio, non autenticazione crittografica. Non utilizzare su una rete non fidata.

## Test

Il self-test del parser e dello stato dei due peer è stato eseguito con Python 3.12.3 x64 su Windows. La disponibilità di Tk 8.6 è stata verificata. L'apertura della GUI, i socket su Windows, la build Unity Android e i test con visori fisici restano da verificare.

Il client `../quest/QuestPoseSender.cs` va importato in una copia di test del progetto Unity, non nel progetto originale attivo. Prima di compilare verificare Unity 6000.6.0f1 con Android Build Support, SDK, NDK e JDK compatibili. Il componente è disattivato per impostazione iniziale; richiede una configurazione esplicita. Il firmware della PS5 non è necessario e non va modificato per questo test.
