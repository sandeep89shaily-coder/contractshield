# ContractShield Web restricted preview

Use the v10-17-deepseek-web branch and Dockerfile.web. Do not launch app.py.
Build: docker build -f Dockerfile.web -t contractshield-web .
Run locally: docker run --rm -p 127.0.0.1:8501:8501 --env-file /secure/path/preview.env contractshield-web

Configure DEEPSEEK_API_KEY and CONTRACTSHIELD_PREVIEW_PASSWORD using the hosting provider's secret store. DEEPSEEK_MODEL may be deepseek-flash or deepseek-v4-pro. Never commit credentials. Use a strong unique preview password.

For hosted testing use HTTPS, an external authentication/access gateway and request/rate limits. Do not expose the container directly to the internet. The preview password alone is not production authentication.

Only synthetic or public nonconfidential samples are authorized. No real client contracts. No claims of Canadian processing, zero retention, or verified legal accuracy.

## Release gates
- Green web regression and container smoke checks.
- Authenticated live DeepSeek smoke test on synthetic content.
- Review recommendation quality against independently checked Ontario examples.
- Verify data handling, upload coverage, provider terms, session isolation and abuse controls.
- Obtain approval before public launch or accepting confidential documents.

The enterprise backup and production website remain unchanged. The hosting service must explicitly use Dockerfile.web or install requirements-web.txt and launch web_app.py. Do not deploy the default enterprise dependencies.
