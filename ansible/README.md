# Ansible (`ansible/`)

Déploiement de la plateforme depuis **pi51**, à partir de sa copie de travail du dépôt (`~/sii`), sans internet
(modop, lot C). Le poste d'administration prépare (NetBox, images, commit) ; pi51 déploie.

| Chemin | Nature | Rôle |
|---|---|---|
| `inventaire/` | **Généré** par `netbox/outils/generer.py` (marque `.genere-par-netbox`), contrôlé par `synchro.py --verifier` | Groupes = clusters ; par nœud (`host_vars/`) : adresse, compte, services de classe A et B, amorçage ; par cluster HA (`group_vars/`) : VIP, maître nominal, services HA, agent. |
| `socle.yml` | Écrit à la main | Docker présent, compte dans le groupe `docker`, registre local dans `daemon.json` (`reload`, jamais `restart`), mises à jour automatiques désactivées, réseaux macvlan, heure par les serveurs de temps locaux (`serveurs_temps` de l'inventaire ; pools Ubuntu renommés en `.desactive`, lot D). Relançable sans changement. |
| `deployer.yml`, `taches/` | Écrits à la main | Fichiers de `configurations/machines/<nœud>/`, amorçage sans écrasement, contrôle des `.env`, puis services selon leur classe (référence, §5.1) : A `up -d` ; B sauvegarde des volumes dans `~/sauvegardes` puis `up -d` ; C procédure HA (modop, §5). |
| `ansible.cfg` | Écrit à la main | Inventaire, clé SSH dédiée, Python des nœuds. |
| `requirements.txt` | Écrit à la main | Versions figées d'Ansible et de ses dépendances. |

Netplan et pare-feu restent manuels. Les `.env` (secrets) ne sont ni créés ni écrasés : un `.env` absent arrête le
déploiement. Un service n'est touché que si son conteneur change (essai à blanc `docker compose --dry-run`).

## Utiliser

Sur le poste : modifier NetBox, `python netbox/outils/synchro.py`, relire, commiter, puis pousser vers pi51 :

```sh
git push plateforme main        # dépôt nu pi51:~/git/sii.git
```

Sur pi51 (`ssh pi51@192.168.10.12`) :

```sh
cd ~/sii && git pull --ff-only  # on n'édite jamais cette copie
cd ansible
~/ansible/bin/ansible-playbook socle.yml    --check --diff   # aperçu
~/ansible/bin/ansible-playbook socle.yml
~/ansible/bin/ansible-playbook deployer.yml --check          # aperçu : fichiers, et « changement prévu » en HA
~/ansible/bin/ansible-playbook deployer.yml [--limit pi51] [-e retour_nominal=false]
```

Limites de `--check` : les commandes Docker (`up -d`, `create`, bascule) ne sont pas simulées ; seuls les essais à
blanc et les contrôles d'état sont joués, et la procédure HA s'arrête après « changement prévu ». Les fichiers ne
sont pas copiés : la détection lit ceux déjà en place sur les nœuds (le diff des fichiers montre le changement). Les
images absentes sont tout de même tirées (sans effet sur les conteneurs) : l'essai à blanc de Compose ignore
`insecure-registries` et échouerait sinon. Un service **nouveau** échoue en `--check` (« Unable to change directory ») :
son dossier n'existe pas encore sur le nœud ; le vrai passage le crée d'abord.

Procédure HA (`hosts: fonctionnel`, deux membres) : un seul maître sinon arrêt ; passif d'abord (`create`, agent
`up -d`, reste passif) ; tout échec arrête le jeu avant de toucher au maître ; bascule (`docker stop` de l'agent du
maître, puis arrêt explicite de ses services HA) ; ancien maître mis à jour ; retour au maître nominal (priorité VRRP la plus haute, pi31) sauf
`-e retour_nominal=false`. Le procédé repart à l'arrêt : « Marche » avec l'accord de l'administrateur
(`tests/plateforme/verifier_chaine_scada.py --marche`), puis `collecte.sh` et `derive.py`.

**Retour arrière** : remettre la version précédente dans NetBox et redéployer. `netbox/genere/publier.sh` reste
utilisable.

## Secrets sur pi51 (hors git)

- `~/.ssh/ansible_ed25519` : clé dédiée de pi51 vers pi31, pi32 et pi51 (distincte de `~/.ssh/id_rsa`, clé des
  synchros) ; sa clé publique est dans `~/.ssh/authorized_keys` des trois nœuds.
- `~/.ansible/become.yml` (droits 600) : mots de passe `sudo` (décision de l'administrateur, 2026-12-02) :

  ```yaml
  mdp_sudo: {pi31: "...", pi32: "...", pi51: "..."}
  ```

## Installer Ansible sur pi51 (reconstruction depuis le poste)

Sans internet sur pi51 : les roues (`linux/arm64`, Python 3.14) sont préparées sur le poste, archivées hors git
dans `D:\Documents\Cyber\archives_plateforme\ansible-roues\`.

```sh
# poste : roues figées (une fois, ou pour changer de version)
pip download -d roues --only-binary=:all: --python-version 3.14 --implementation cp \
  --platform manylinux_2_28_aarch64 --platform manylinux_2_17_aarch64 --platform manylinux2014_aarch64 \
  -r ansible/requirements.txt pip==25.3
scp -r roues pi51@192.168.10.12:ansible-roues
# pi51 : environnement dédié (python3-venv absent : venv sans pip, pip lancé depuis sa roue)
python3 -m venv --without-pip ~/ansible
~/ansible/bin/python ~/ansible-roues/pip-25.3-py3-none-any.whl/pip install --no-index --find-links ~/ansible-roues pip==25.3
~/ansible/bin/pip install --no-index --find-links ~/ansible-roues -r ~/sii/ansible/requirements.txt
```

Dépôt : `git init --bare ~/git/sii.git` ; sur le poste `git remote add plateforme pi51@192.168.10.12:git/sii.git`
puis `git push plateforme main` ; sur pi51 `git clone ~/git/sii.git ~/sii`.
