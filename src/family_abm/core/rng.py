"""Flux aléatoires nommés (ODD §4.1 Stochasticity, S4).

Un ``SeedSequence`` racine engendre un générateur par usage. La clé d'un flux dérive de son
NOM (CRC-32), pas de sa position dans ``NAMES`` : ajouter un flux ou tirer dans un flux ne
décale jamais les autres. Chaque foyer reçoit ses propres flux, dérivés de
``(seed, household_index)`` comme ``SeedSequence(seed).spawn`` : un foyer donne la même
trajectoire qu'il soit simulé seul ou dans une population.

Un flux se lit de deux façons : en suite (``streams[nom]``), chaque tirage dépendant du nombre
de tirages qui l'ont précédé ; ou par usage (``for_use``), chaque usage ayant son générateur,
dérivé de sa clé (le pas, le domaine…), sans dépendre des usages précédents.
"""

import math
import zlib

import numpy as np


def stochastic_round(value: float, rng: np.random.Generator) -> int:
    """``⌊p̃⌋ + Bernoulli(p̃ − ⌊p̃⌋)`` : arrondi d'un paramètre entier à un usage (SM1, D-03).

    Un tirage est fait même quand la partie fractionnaire est nulle : le nombre de tirages
    ne dépend pas des valeurs du calendrier, si bien que faire varier une ancre (criblage de
    Morris) ne décale pas le flux des autres usages (J39 c).
    """
    whole = math.floor(value)
    return whole + int(rng.random() < value - whole)


class RngStreams:
    """Un ``SeedSequence`` racine → sous-générateurs nommés, stables."""

    NAMES: tuple[str, ...] = (
        "init",  # initialisation de la population (V3)
        "labour",  # transitions d'emploi, embauche (SM2)
        "health",  # chocs de santé et gravité, guérison (SM2, SM3)
        "attention",  # options présentées à l'esprit : mélange, ι, arrondi de K (v2 SM13, J88)
        "plans",  # échéance R d'un plan compilé en régime on_trigger (ODD v2 SM6.3, J71)
        "inference",  # graine d'une requête au modèle de langage, par délibération et essai (J95)
        "scenario",  # tirages des scénarios (SM2)
        "transfers",  # transferts reçus d'autres ménages (SM2 ; ODD §4.1, amendement J50)
        "scheduling",  # ordre du TEMPS 3, sans effet sur le résultat (ODD §3.2, J39)
        "invariant_sampling",  # run vérifié à chaque pas ou périodiquement (J28)
    )

    def __init__(self, seed: int) -> None:
        if isinstance(seed, bool) or not isinstance(seed, int) or seed < 0:
            raise ValueError(f"graine invalide (entier ≥ 0 attendu) : {seed!r}")
        self.seed = seed
        self._spawn_key: tuple[int, ...] = ()
        self._generators: dict[str, np.random.Generator] = {}

    def __getitem__(self, name: str) -> np.random.Generator:
        generator = self._generators.get(name)
        if generator is None:
            if name not in self.NAMES:
                raise KeyError(f"flux aléatoire inconnu : {name!r} (déclarés : {self.NAMES})")
            sequence = np.random.SeedSequence(
                self.seed, spawn_key=(*self._spawn_key, zlib.crc32(name.encode("utf-8")))
            )
            generator = np.random.default_rng(sequence)
            self._generators[name] = generator
        return generator

    def for_use(self, name: str, step: int, *labels: str) -> np.random.Generator:
        """Générateur neuf, propre à un usage du flux ``name`` au pas ``step``, désigné par
        ``labels``.

        Parameters
        ----------
        name
            Flux déclaré dans ``NAMES``.
        step
            Pas de l'usage, entier de [0, 2³²) : un seul mot de la clé.
        labels
            Textes qui désignent l'usage, par exemple (domaine, membre), chacun réduit à son
            CRC-32. La même clé redonne les mêmes tirages ; le pas tient toujours la première
            place, si bien qu'un texte ne se confond jamais avec un pas.

        Raises
        ------
        KeyError
            Flux non déclaré.
        TypeError
            Pas qui n'est pas un entier, ou libellé qui n'est pas un texte.
        ValueError
            Pas hors de [0, 2³²).

        Notes
        -----
        Les tirages d'un usage ne dépendent ni du nombre ni de l'ordre des usages précédents :
        deux trajectoires qui diffèrent par le nombre de leurs délibérations gardent des
        nombres aléatoires communs au même pas.
        """
        if name not in self.NAMES:
            raise KeyError(f"flux aléatoire inconnu : {name!r} (déclarés : {self.NAMES})")
        if isinstance(step, bool) or not isinstance(step, int):
            raise TypeError(f"flux {name!r} : pas d'usage non entier {step!r}")
        if not 0 <= step < 2**32:
            raise ValueError(f"flux {name!r} : pas d'usage hors de [0, 2³²) : {step}")
        if not all(isinstance(label, str) for label in labels):
            raise TypeError(f"flux {name!r} : libellés d'usage non textuels {labels!r}")
        words = (step, *(zlib.crc32(label.encode()) for label in labels))
        spawn_key = (*self._spawn_key, zlib.crc32(name.encode("utf-8")), *words)
        return np.random.default_rng(np.random.SeedSequence(self.seed, spawn_key=spawn_key))

    def for_household(self, household_index: int) -> "RngStreams":
        """Flux propres au foyer ``household_index`` (équivalent à ``spawn`` indexé)."""
        return self._child(household_index)

    def for_member(self, member_index: int) -> "RngStreams":
        """Flux propres au membre ``member_index`` d'un foyer : un tirage d'une personne ne
        dépend pas de l'ordre de passage des autres au Temps 1 (01 §4, point 2)."""
        return self._child(member_index)

    def _child(self, index: int) -> "RngStreams":
        if index < 0:
            raise ValueError(f"indice de sous-flux négatif : {index}")
        child = RngStreams(self.seed)
        child._spawn_key = (*self._spawn_key, index)
        return child
