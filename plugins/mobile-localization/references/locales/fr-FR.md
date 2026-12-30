# fr-FR · Français (France)

## Address and UI grammar

For general service copy, use **vous** unless the approved voice and nearby
screens establish **tu**. Keep the matching imperative and possessive.
“Saisissez votre code” and “Saisis ton code” serve different registers.
Avoid switching after a failed attempt. An infinitive action label can be
neutral in both.

- Use a verb for an action (“Enregistrer”, “Modifier le profil”) and a
  noun for a destination (“Réglages”). Keep system labels exact in context.
  “Terminé” closes a completed step. “Continuer” advances a flow.
- Supply natural articles and contractions. Use “Accéder au compte”,
  “Conditions d’utilisation”, “Ouvrir l’app”. Check elision against a
  variable’s actual values. Avoid choosing “le” or “la” for a dynamic
  title that can have several genders.
- Agree adjectives and participles with the referent where required.
  “Photo enregistrée”, “Fichiers supprimés”, “Les notes que vous avez
  créées”. Avoid guessing the user’s gender. “Connexion réussie” works for
  a successful sign-in without “Vous êtes connecté(e)”.
- Check false friends. “Actuellement” describes the current moment,
  “éventuellement” a possibility. “Support” can mean a medium. “Contacter
  l’assistance” is clearer for customer help. Align “courriel”, “e-mail”
  or “adresse e-mail” with this product’s French terminology.

## Counts, typography and formats

Cardinal `one` covers an integer part of 0 or 1, including 1,5. Compare
“0 fichier”, “1 fichier” and “2 fichiers”. Use `many` for nonzero multiples
of a million with no visible decimals and CLDR exponent `e = 0`, or when
`e` lies outside 0–5. Test “1 million de fichiers” with the actual formatter before
adding a connector. Use `other` for the remainder. Check “Aucun fichier”
against “Aucune photo” if the UI provides a separate empty state.

Keep accents on capitals and use sentence case. In ordinary French prose,
prefer typographic apostrophes, nonbreaking space inside « guillemets » and
before a colon, and narrow nonbreaking space before a question mark,
exclamation point or semicolon where supported. In “Supprimer ?” the narrow
nonbreaking space (U+202F) keeps the question mark on the same line. Follow the
project’s supported spacing. Leave code, URLs and formatting tokens intact.

Typical displays include “12 345,60 €”, “4,5 km”, “05/03/2027”,
“5 mars” and “16:30”. Group digits with narrow nonbreaking spaces. Keep
currency, units and dynamic values as supplied by the app.

## Screen checks

| Situation | Problem wording | Better with the stated behavior |
|---|---|---|
| Photo save failed, retry available | « Oups, erreur ! » | « Impossible d’enregistrer la photo. Réessayez. » |
| Start a collection | « Débutez votre aventure » | « Créez votre première collection » |
| Review the basket | « Payer » | « Voir le panier » |
| End subscription renewal | « Supprimer le compte » | « Résilier l’abonnement » |
| Restore access to purchases | « Acheter à nouveau » | « Restaurer les achats » |

Preserve “par mois” versus “facturé à l’année”, the length of any free
period, automatic renewal and the effect of cancellation.
Keep “à partir de 9,99 €” for a starting price. In a checkout summary,
“frais inclus” and “hors frais” imply different totals. Check the fee
line and the amount the button authorizes.

[CLDR 49 French formats](https://www.unicode.org/cldr/charts/49/summary/fr.html) ·
[Cardinals](https://www.unicode.org/cldr/charts/49/supplemental/language_plural_rules.html#fr) ·
[Foundation formatting](https://developer.apple.com/documentation/foundation/formatstyle)
