# ContractShield for Word

The add-in installs itself. If you ran the ContractShield installer and left
the "Add ContractShield to Microsoft Word" box ticked, there is nothing to do:
open Word, Home tab, ContractShield group, **Review contract**.

Keep ContractShield running while you use the pane. It stops with the app.

## What the pane does

**Review document** and **Review selection** run the deterministic pass: the
Ontario RTA rules, the federal statutory checks, the clause checklist and your
own firm policy positions. No model call, no cost, and it works with no
credentials configured. Findings tagged *Verified against statute* cite the
provision. Findings tagged *AI analysis* are model judgement and say so.

**Explain selection** needs a model configured in the desktop app.

**Insert replacement** puts the compliant clause into the document as a
tracked change, so nothing is silently rewritten and you accept or reject it
like any other markup.

## How it reaches ContractShield

Word talks to two listeners on your own machine and nothing else:

| | Address | Purpose |
|---|---|---|
| Pane | `https://127.0.0.1:8734` | serves the pane itself to Word |
| API | `http://127.0.0.1:8733` | receives the document text, returns findings |

Both are loopback addresses. Traffic on them never reaches a network
interface. The only thing that leaves your machine is a model call from
**Explain selection**, which goes through the provider and redaction settings
you already configured in the desktop app. The pane holds no credentials and
never contacts a provider directly.

## The certificate

Office refuses to load a task pane over plain HTTP. So ContractShield issues
its own certificate for `127.0.0.1` at first run and the installer trusts it
for your Windows account.

That is a real thing to ask, so here is exactly what it covers:

- valid for `localhost`, `127.0.0.1` and `::1`, and nothing else, so it cannot
  be used to impersonate any website
- not a certificate authority, so trusting it cannot be leveraged into
  trusting anything further
- the private key is written into your own AppData folder, owner-readable
  only, and never leaves the machine
- installed in your user's root store, not the machine store, so it grants
  nothing to other accounts on the same PC
- removed by the uninstaller

The Word tab in ContractShield shows the SHA-256 fingerprint of the
certificate actually in use. You can compare it against what Windows lists
under Manage user certificates, Trusted Root Certification Authorities.

## Installing by hand

If you copied the files rather than running the installer, run this once from
the ContractShield folder:

```
powershell -ExecutionPolicy Bypass -File installer\register_word_addin.ps1
```

It writes one per-user registry value, trusts the certificate for your account,
and checks the pane actually serves before reporting success. It does not need
administrator rights. Restart Word afterwards.

## Removing it

```
powershell -ExecutionPolicy Bypass -File installer\uninstall_word_addin.ps1
```

Removes the ribbon button, untrusts the certificate, deletes its private key
and clears Word's add-in cache. Your matter history and firm policy library are
deliberately left alone: those are your work product and your clients'
information, and a lawyer may be required to retain them.

## If the button does nothing

Open the **Word** tab in ContractShield. It reports whether each listener came
up and whether the add-in is registered. The usual cause is that ContractShield
is closed, or that a second copy is already running and holding the ports.
