# pt-BR · Português (Brasil)

## Address and UI grammar

In general Brazilian consumer copy, **você** takes third-person verbs.
“Você pode editar seu perfil” pairs with “Escolha uma foto”. Omit “você”
when the verb is clear. Use “o senhor” or “a senhora” only in a product
that calls for that formality and has evidence for the address. Regional
“tu” can be deliberate. Keep it tied to a documented audience. Avoid
alternating address systems across one flow.

- Use short infinitives for actions (“Salvar”, “Entrar”, “Criar conta”)
  and direct instructions in help (“Digite o código”, “Toque em Editar”).
  “Downloads” or “Arquivos” may name a destination. “Baixar” starts a
  download. “Enviar” can mean upload when the destination is clear.
- Prefer “celular”, “tela”, “arquivo”, “senha”, “usuário”, “aplicativo”
  or “app” according to product vocabulary. “Telemóvel”, “ecrã”, “ficheiro”,
  “palavra-passe” and “utilizador” suggest pt-PT. Preserve official names,
  addresses and quotations. Check “Carregando…” against “A carregar…”.
- Keep contractions and prepositions natural. “Entre na conta”, “Acesse
  o perfil”, “Voltar à tela inicial”. Shorten “Realizar a exclusão” to
  “Excluir” on a delete button. Use “Remover da lista” if only list membership
  changes. “Aplicar filtros” and “Solicitar reembolso” carry
  different meanings of “apply”. Check whether “cancelar” dismisses a
  dialog or ends a service.
- Agree with objects, as in “Foto salva” and “Arquivos enviados”. Avoid
  inferring a person’s gender. “Acesso liberado” can announce a granted
  entitlement without “Você está autorizado(a)”. Keep friendly conversational
  phrasing out of payment and privacy errors when it would trivialize them.

## Counts, typography and formats

Use the CLDR `pt` cardinal rule for Brazil. The separate `pt_PT` rule
differs. An integer part of 0 or 1 takes `one`, including 1,5. Try
“0 arquivo”, “1 arquivo” and “2 arquivos”. An existing zero-specific empty
state may read more naturally as “Nenhum arquivo”. Keep any required count
token. Use `many` for nonzero multiples of a million with no visible decimals
and CLDR exponent `e = 0`, or when `e` lies outside 0–5. Check “1 milhão de arquivos”
with the actual formatter. Use `other` otherwise.

Use sentence case and preserve accents on capitals. Keep question and
exclamation marks against the preceding text. Examples include
“R$ 12.345,60”, “4,5 km”, “05/03/2027”, “5 de março” and “16:30”. Use
lowercase names of months. Keep the actual currency and unit intact.
Respect runtime formatting of prices, dates and measurements.

## Screen checks

| Situation | Problem wording | Better with the stated behavior |
|---|---|---|
| File save failed, retry available | “Falha na operação do ficheiro.” | “Não foi possível salvar o arquivo. Tente de novo.” |
| First list | “Dê início à sua experiência” | “Crie sua primeira lista” |
| Download a file to a phone | “Descarregar o ficheiro para o telemóvel” | “Baixar o arquivo no celular” |
| Stop renewal | “Excluir conta” | “Cancelar assinatura” |
| Retrieve past purchases | “Comprar novamente” | “Restaurar compras” |

Keep “teste grátis” distinct from a free plan. Preserve eligibility,
renewal date, price and charge interval. “Por mês” can be an equivalent
rate on a plan with “cobrança anual”. A purchase “em 12 parcelas de
R$ 10,00” specifies a finite installment plan. “Assinatura de R$ 10,00
por mês” suggests recurring billing. Verify the total and the number of
installments before shortening a checkout label.

[CLDR 49 Portuguese formats](https://www.unicode.org/cldr/charts/49/summary/pt.html) ·
[Cardinals](https://www.unicode.org/cldr/charts/49/supplemental/language_plural_rules.html#pt) ·
[Foundation formatting](https://developer.apple.com/documentation/foundation/formatstyle)
