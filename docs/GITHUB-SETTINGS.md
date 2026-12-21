# GitHub settings to switch on (only the account owner can do these)

A coding session cannot change repository settings, so these are a short click list. Tick each one off.
Everything here is free on a public repository.

## Right after the repository is created

- [ ] **Settings > Pages > Build and deployment > Source = GitHub Actions** (not "Deploy from a branch").
- [ ] **Settings > General > Features**: untick Wikis, Projects and Discussions. Keep Issues off too unless you want them.
- [ ] **Settings > General > Pull Requests**: allow squash merging only; tick "Automatically delete head branches".
- [ ] **Settings > Actions > General**
  - Actions permissions: "Allow ronishmehtawork-gif, and select non-ronishmehtawork-gif, actions and reusable workflows", and allow only `actions/*` (the pinned GitHub-made actions this site uses).
  - Workflow permissions: **Read repository contents and packages permissions** (not read and write); leave "Allow GitHub Actions to create and approve pull requests" unticked.
  - Fork pull request workflows: "Require approval for all outside collaborators".
- [ ] **Settings > Rules > Rulesets > New ruleset > Import a ruleset**: choose `.github/rulesets/main-protection.json` from this repository, check that Enforcement is Active, and save. (It stops anyone deleting or force-pushing `main` and requires the "check" run to pass.)
  The first time, push the first commit **before** importing, because the "check" run has to exist once for GitHub to offer it.
- [ ] **Settings > Environments > github-pages > Deployment branches and tags**: "Selected branches and tags" > add `main` only.
- [ ] **Settings > Code security** (all free on public repositories): switch on Dependabot alerts, Dependabot security updates, Secret scanning and **Push protection**, and Private vulnerability reporting.

## Connecting the domain (see docs/HOSTING.md for the order)

- [ ] Settings > Pages > Custom domain = `nuvontcapital.com`, then add the TXT record GitHub shows (`_github-pages-challenge-ronishmehtawork-gif`) at GoDaddy. A verified domain cannot be claimed by anyone else's repository.
- [ ] After the DNS check passes: tick **Enforce HTTPS**.

## Accounts

- [ ] GitHub account `ronishmehtawork-gif`: two-factor authentication on (authenticator app or security key), recovery codes saved offline.
- [ ] GoDaddy account: two-factor authentication on; **Domain lock** on for nuvontcapital.com; auto-renew on; check the domain contact email is one you can still read.
- [ ] Nobody else is added as a collaborator unless you decide so; if you add someone later, give them "Write" at most.
