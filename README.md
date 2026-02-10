# Ao Seu Lado • Análise Financeira (sem Excel)

App Streamlit para substituir o fluxo em Excel/PowerPivot:

- Upload de **Base de Beneficiários** + **Ficha Médica** (CSV ou XLSX)
- **Mapeamento com confirmação** (o app sugere mesmo se os nomes mudarem)
- Você pode **mapear vários identificadores** e escolher qual usar na etapa de Configuração
- Cálculo: **Tempo de Programa**, **Grupos (G1..G4)**, **Momento Mês**, **Antes/Depois**
- Resultados gerais e por grupos + filtros dinâmicos
- **Outliers** com explicação (top custos, serviço, agrupamento, internamento)
- Exportação em CSV

## Rodar

### Docker
```bash
docker compose up --build
```
Acesse http://localhost:8501

### Local
```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
source .venv/bin/activate
pip install -r requirements.txt
streamlit run streamlit_app.py
```
