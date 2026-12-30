import { PresetsPayload } from "@/types/pipeline";

export const DEFAULT_PRESETS: PresetsPayload = {
  "active_dataset": "day1_3",
  "places": [
    {
      "place_code": "C3",
      "name": "Bastian Mawatha / Olcott Mawatha",
      "camera_ids": [
        "C16"
      ],
      "camera_label": "C16 Camera",
      "default_count_mode": "both",
      "inbound_movements": [
        "M2: B to D \u2014 W. E. Bastian Mw (LK045) -> Olcott Mw west (LK044)",
        "M3: B to C \u2014 W. E. Bastian Mw (LK045) -> Road to Fort Railway Station",
        "M7: B to A \u2014 W. E. Bastian Mw (LK045) -> Olcott Mw east (LK027)"
      ],
      "outbound_movements": [],
      "internal_movements": [
        "M1 (A->D)",
        "M4 (D->A)",
        "M5 (D->D U-turn)",
        "M6 (A->A U-turn)"
      ],
      "external_movements": [],
      "note": "All seven turning movements counted; only M2, M3, M7 (from Bastian Mw) form the cordon / S3 count. No outbound movement.",
      "default_line": [
        [
          0.24,
          0.395
        ],
        [
          0.555,
          0.365
        ]
      ],
      "default_inbound": "down",
      "default_line_source": "C3 / C16_Lens1 4-Arm O-D Gates (Inbound/Internal + U-turns)",
      "default_gates": [
        {
          "arm": "A",
          "line": [
            [
              0.215,
              0.418
            ],
            [
              0.235,
              0.725
            ]
          ],
          "label": "Olcott Mw east (LK027)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.24,
              0.395
            ],
            [
              0.555,
              0.365
            ]
          ],
          "label": "W. E. Bastian Mw (LK045)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.575,
              0.375
            ],
            [
              0.805,
              0.895
            ]
          ],
          "label": "Fort Railway Stn Rd"
        },
        {
          "arm": "D",
          "line": [
            [
              0.31,
              0.92
            ],
            [
              0.785,
              0.92
            ]
          ],
          "label": "Olcott Mw west (LK044)"
        }
      ],
      "arms": [
        "A",
        "B",
        "C",
        "D"
      ],
      "arm_labels": {
        "A": "Olcott Mw east (LK027)",
        "B": "W. E. Bastian Mw (LK045)",
        "C": "Fort Railway Stn Rd",
        "D": "Olcott Mw west (LK044)"
      },
      "arm_zones": {
        "A": "inside",
        "B": "outside",
        "C": "inside",
        "D": "inside"
      },
      "entry_only_arms": [
        "B"
      ],
      "exit_only_arms": [
        "C"
      ],
      "od_movements": {
        "A->D": {
          "id": "M1",
          "type": "internal"
        },
        "B->D": {
          "id": "M2",
          "type": "inbound"
        },
        "B->C": {
          "id": "M3",
          "type": "inbound"
        },
        "D->A": {
          "id": "M4",
          "type": "internal"
        },
        "D->D": {
          "id": "M5",
          "type": "internal"
        },
        "A->A": {
          "id": "M6",
          "type": "internal"
        },
        "B->A": {
          "id": "M7",
          "type": "inbound"
        }
      }
    },
    {
      "place_code": "C4",
      "name": "Olcott Mawatha east / Saunders Place / Mihindu Mawatha",
      "camera_ids": [],
      "camera_label": "C4 Cordon",
      "default_count_mode": "both",
      "inbound_movements": [
        "M3: C to A \u2014 Olcott Mw east (LK025) -> Olcott Mw west (LK023)",
        "M4: C to B \u2014 Olcott Mw east (LK025) -> Saunders Pl (LK024)"
      ],
      "outbound_movements": [
        "M2: A to C \u2014 Olcott Mw west (LK023) -> Olcott Mw east (LK025)",
        "M5: B to C \u2014 Saunders Pl (LK024) -> Olcott Mw east (LK025)",
        "M6: A to D \u2014 Olcott Mw west (LK023) -> Mihindu Mw (LK026)",
        "M7: B to D \u2014 Saunders Pl (LK024) -> Mihindu Mw (LK026)"
      ],
      "internal_movements": [
        "M1 (A->B)"
      ],
      "external_movements": [
        "M8 (C->D)"
      ],
      "note": "Olcott Mw east (LK025) and Mihindu Mw (LK026) are outside roads.",
      "default_line": null,
      "default_inbound": "left",
      "default_line_source": "",
      "arms": [
        "A",
        "B",
        "C",
        "D"
      ],
      "arm_labels": {
        "A": "Olcott Mw west (LK023)",
        "B": "Saunders Pl (LK024)",
        "C": "Olcott Mw east (LK025)",
        "D": "Mihindu Mw (LK026)"
      },
      "arm_zones": {
        "A": "inside",
        "B": "inside",
        "C": "outside",
        "D": "outside"
      },
      "entry_only_arms": [],
      "exit_only_arms": [],
      "od_movements": {
        "A->B": {
          "id": "M1",
          "type": "internal"
        },
        "A->C": {
          "id": "M2",
          "type": "outbound"
        },
        "C->A": {
          "id": "M3",
          "type": "inbound"
        },
        "C->B": {
          "id": "M4",
          "type": "inbound"
        },
        "B->C": {
          "id": "M5",
          "type": "outbound"
        },
        "A->D": {
          "id": "M6",
          "type": "outbound"
        },
        "B->D": {
          "id": "M7",
          "type": "outbound"
        },
        "C->D": {
          "id": "M8",
          "type": "external"
        }
      }
    },
    {
      "place_code": "C5",
      "name": "Old Moor Street / Dam Street",
      "camera_ids": [
        "C1",
        "C11",
        "C12"
      ],
      "camera_label": "C1 / C11 / C12 Camera",
      "default_count_mode": "both",
      "inbound_movements": [
        "M6: C to B \u2014 Old Moor St (LK048) -> Saunders Pl north (LK047)",
        "M8: C to E \u2014 Old Moor St (LK048) -> Saunders Pl south (LK046)",
        "M9: D to B \u2014 Dam St east (LK049) -> Saunders Pl north (LK047)",
        "M10: D to E \u2014 Dam St east (LK049) -> Saunders Pl south (LK046)"
      ],
      "outbound_movements": [
        "M2: A to D \u2014 Dam St west (LK050) -> Dam St east (LK049)",
        "M4: B to D \u2014 Saunders Pl north (LK047) -> Dam St east (LK049)",
        "M12: E to D \u2014 Saunders Pl south (LK046) -> Dam St east (LK049)"
      ],
      "internal_movements": [
        "M1 (A->B)",
        "M3 (A->E)",
        "M5 (B->E)",
        "M11 (E->B)"
      ],
      "external_movements": [
        "M7 (C->D)"
      ],
      "note": "Old Moor Street and Dam Street west are one-way towards the junction.",
      "default_line": [
        [
          0.395,
          0.58
        ],
        [
          0.895,
          0.632
        ]
      ],
      "default_inbound": "down",
      "default_line_source": "C5 / C1_Lens1 5-Arm O-D Gates (Inbound/Outbound/Internal/External)",
      "default_gates": [
        {
          "arm": "A",
          "line": [
            [
              0.065,
              0.572
            ],
            [
              0.265,
              0.592
            ]
          ],
          "label": "Dam St west (LK050)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.395,
              0.58
            ],
            [
              0.895,
              0.632
            ]
          ],
          "label": "Saunders Pl north (LK047)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.895,
              0.64
            ],
            [
              0.92,
              0.795
            ]
          ],
          "label": "Old Moor St (LK048)"
        },
        {
          "arm": "D",
          "line": [
            [
              0.92,
              0.805
            ],
            [
              0.715,
              0.925
            ]
          ],
          "label": "Dam St east (LK049)"
        },
        {
          "arm": "E",
          "line": [
            [
              0.095,
              0.61
            ],
            [
              0.115,
              0.905
            ],
            [
              0.695,
              0.925
            ]
          ],
          "label": "Saunders Pl south (LK046)"
        }
      ],
      "arms": [
        "A",
        "B",
        "C",
        "D",
        "E"
      ],
      "arm_labels": {
        "A": "Dam St west (LK050)",
        "B": "Saunders Pl north (LK047)",
        "C": "Old Moor St (LK048)",
        "D": "Dam St east (LK049)",
        "E": "Saunders Pl south (LK046)"
      },
      "arm_zones": {
        "A": "inside",
        "B": "inside",
        "C": "outside",
        "D": "outside",
        "E": "inside"
      },
      "entry_only_arms": [
        "A",
        "C"
      ],
      "exit_only_arms": [],
      "od_movements": {
        "A->B": {
          "id": "M1",
          "type": "internal"
        },
        "A->D": {
          "id": "M2",
          "type": "outbound"
        },
        "A->E": {
          "id": "M3",
          "type": "internal"
        },
        "B->D": {
          "id": "M4",
          "type": "outbound"
        },
        "B->E": {
          "id": "M5",
          "type": "internal"
        },
        "C->B": {
          "id": "M6",
          "type": "inbound"
        },
        "C->D": {
          "id": "M7",
          "type": "external"
        },
        "C->E": {
          "id": "M8",
          "type": "inbound"
        },
        "D->B": {
          "id": "M9",
          "type": "inbound"
        },
        "D->E": {
          "id": "M10",
          "type": "inbound"
        },
        "E->B": {
          "id": "M11",
          "type": "internal"
        },
        "E->D": {
          "id": "M12",
          "type": "outbound"
        }
      }
    },
    {
      "place_code": "C6",
      "name": "New Moor Street / Saunders Place",
      "camera_ids": [
        "C21",
        "C15"
      ],
      "camera_label": "C21 / C15 Camera",
      "default_count_mode": "outbound",
      "inbound_movements": [],
      "outbound_movements": [
        "M1: A to C \u2014 New Moor St west (LK053) -> New Moor St east (LK052)",
        "M3: B to C \u2014 Saunders Pl north (LK051) -> New Moor St east (LK052)",
        "M6: D to C \u2014 Saunders Pl south (LK047) -> New Moor St east (LK052)"
      ],
      "internal_movements": [
        "M2 (A->D)",
        "M4 (B->D)",
        "M5 (D->B)"
      ],
      "external_movements": [],
      "note": "There is no inbound movement at this point.",
      "default_line": null,
      "default_inbound": "right",
      "default_line_source": "",
      "arms": [
        "A",
        "B",
        "C",
        "D"
      ],
      "arm_labels": {
        "A": "New Moor St west (LK053)",
        "B": "Saunders Pl north (LK051)",
        "C": "New Moor St east (LK052)",
        "D": "Saunders Pl south (LK047)"
      },
      "arm_zones": {
        "A": "inside",
        "B": "inside",
        "C": "outside",
        "D": "inside"
      },
      "entry_only_arms": [
        "A"
      ],
      "exit_only_arms": [
        "C"
      ],
      "od_movements": {
        "A->C": {
          "id": "M1",
          "type": "outbound"
        },
        "A->D": {
          "id": "M2",
          "type": "internal"
        },
        "B->C": {
          "id": "M3",
          "type": "outbound"
        },
        "B->D": {
          "id": "M4",
          "type": "internal"
        },
        "D->B": {
          "id": "M5",
          "type": "internal"
        },
        "D->C": {
          "id": "M6",
          "type": "outbound"
        }
      }
    },
    {
      "place_code": "C7",
      "name": "Central Road / Saunders Place",
      "camera_ids": [
        "C18",
        "C4"
      ],
      "camera_label": "C18 / C4 Camera",
      "default_count_mode": "inbound",
      "inbound_movements": [
        "M1: A to C \u2014 Central Rd east (LK054) -> Central Rd west (LK033)",
        "M2: A to B \u2014 Central Rd east (LK054) -> Saunders Pl (LK051)"
      ],
      "outbound_movements": [],
      "internal_movements": [
        "M3 (B->C)"
      ],
      "external_movements": [],
      "note": "There is no outbound movement at this point.",
      "default_line": [
        [
          0.06,
          0.61
        ],
        [
          0.555,
          0.535
        ]
      ],
      "default_inbound": "down",
      "default_line_source": "C7 / C18_Lens2 3-Arm O-D Gates (Inbound/Internal)",
      "default_gates": [
        {
          "arm": "A",
          "line": [
            [
              0.06,
              0.61
            ],
            [
              0.555,
              0.535
            ]
          ],
          "label": "Central Rd east (LK054)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.79,
              0.488
            ],
            [
              0.985,
              0.642
            ]
          ],
          "label": "Saunders Pl (LK051)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.125,
              0.905
            ],
            [
              0.98,
              0.765
            ]
          ],
          "label": "Central Rd west (LK033)"
        }
      ],
      "arms": [
        "A",
        "B",
        "C"
      ],
      "arm_labels": {
        "A": "Central Rd east (LK054)",
        "B": "Saunders Pl (LK051)",
        "C": "Central Rd west (LK033)"
      },
      "arm_zones": {
        "A": "outside",
        "B": "inside",
        "C": "inside"
      },
      "entry_only_arms": [
        "A"
      ],
      "exit_only_arms": [
        "C"
      ],
      "od_movements": {
        "A->C": {
          "id": "M1",
          "type": "inbound"
        },
        "A->B": {
          "id": "M2",
          "type": "inbound"
        },
        "B->C": {
          "id": "M3",
          "type": "internal"
        }
      }
    },
    {
      "place_code": "C9",
      "name": "Sir Ratnajothi Saravanamuttu Mawatha / St Paul's Mawatha (also S6)",
      "camera_ids": [
        "C36",
        "C14"
      ],
      "camera_label": "C36 / C14 Camera",
      "default_count_mode": "outbound",
      "inbound_movements": [],
      "outbound_movements": [
        "M1: A to C \u2014 Sir Ratnajothi Mw west (LK034) -> east (LK056) [also S6]",
        "M3: B to C \u2014 St Paul's Mw (LK055) -> Sir Ratnajothi Mw east (LK056) [also S6]"
      ],
      "internal_movements": [
        "M2 (A->B)"
      ],
      "external_movements": [],
      "note": "There is no inbound movement at this point. M1 and M3 are also corridor count S6 on LK056.",
      "default_line": [
        [
          0.025,
          0.72
        ],
        [
          0.555,
          0.895
        ]
      ],
      "default_inbound": "up",
      "default_line_source": "C9 / C36_Lens2 3-Arm O-D Gates (Outbound/Internal)",
      "default_gates": [
        {
          "arm": "A",
          "line": [
            [
              0.195,
              0.315
            ],
            [
              0.735,
              0.355
            ]
          ],
          "label": "Sir Ratnajothi Mw west (LK034)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.755,
              0.375
            ],
            [
              0.655,
              0.685
            ]
          ],
          "label": "St Paul's Mw (LK055)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.025,
              0.72
            ],
            [
              0.555,
              0.895
            ]
          ],
          "label": "Sir Ratnajothi Mw east (LK056)"
        }
      ],
      "arms": [
        "A",
        "B",
        "C"
      ],
      "arm_labels": {
        "A": "Sir Ratnajothi Mw west (LK034)",
        "B": "St Paul's Mw (LK055)",
        "C": "Sir Ratnajothi Mw east (LK056)"
      },
      "arm_zones": {
        "A": "inside",
        "B": "inside",
        "C": "outside"
      },
      "entry_only_arms": [
        "A"
      ],
      "exit_only_arms": [
        "C"
      ],
      "od_movements": {
        "A->C": {
          "id": "M1",
          "type": "outbound"
        },
        "A->B": {
          "id": "M2",
          "type": "internal"
        },
        "B->C": {
          "id": "M3",
          "type": "outbound"
        }
      }
    },
    {
      "place_code": "C10",
      "name": "Sri Kathiresan Street / St Paul's Mawatha",
      "camera_ids": [
        "C24"
      ],
      "camera_label": "C24 Camera",
      "default_count_mode": "inbound",
      "inbound_movements": [
        "M3: B to C \u2014 Sri Kathiresan St north (LK068) -> St Paul's Mw east (LK055)",
        "M4: B to D \u2014 Sri Kathiresan St north (LK068) -> Sri Kathiresan St south (LK036)",
        "M5: B to A \u2014 Sri Kathiresan St north (LK068) -> St Paul's Mw west (LK067)"
      ],
      "outbound_movements": [],
      "internal_movements": [
        "M1 (A->C)",
        "M2 (A->D)",
        "M6 (C->D)",
        "M7 (C->A)"
      ],
      "external_movements": [],
      "note": "There is no outbound movement at this point.",
      "default_line": null,
      "default_inbound": "down",
      "default_line_source": "",
      "arms": [
        "A",
        "B",
        "C",
        "D"
      ],
      "arm_labels": {
        "A": "St Paul's Mw west (LK067)",
        "B": "Sri Kathiresan St north (LK068)",
        "C": "St Paul's Mw east (LK055)",
        "D": "Sri Kathiresan St south (LK036)"
      },
      "arm_zones": {
        "A": "inside",
        "B": "outside",
        "C": "inside",
        "D": "inside"
      },
      "entry_only_arms": [
        "B"
      ],
      "exit_only_arms": [
        "D"
      ],
      "od_movements": {
        "A->C": {
          "id": "M1",
          "type": "internal"
        },
        "A->D": {
          "id": "M2",
          "type": "internal"
        },
        "B->C": {
          "id": "M3",
          "type": "inbound"
        },
        "B->D": {
          "id": "M4",
          "type": "inbound"
        },
        "B->A": {
          "id": "M5",
          "type": "inbound"
        },
        "C->D": {
          "id": "M6",
          "type": "internal"
        },
        "C->A": {
          "id": "M7",
          "type": "internal"
        }
      }
    },
    {
      "place_code": "C11",
      "name": "Sea Street / St Paul's Mawatha",
      "camera_ids": [
        "C2"
      ],
      "camera_label": "C2 Camera",
      "default_count_mode": "outbound",
      "inbound_movements": [],
      "outbound_movements": [
        "M1: A to B \u2014 Sea St south (LK066) -> Sea St north (LK069)"
      ],
      "internal_movements": [
        "M2 (A->C)"
      ],
      "external_movements": [],
      "note": "There is no inbound movement at this point. M2 goes into St Paul's Mawatha (LK067).",
      "default_line": [
        [
          0.12,
          0.712
        ],
        [
          0.195,
          0.998
        ]
      ],
      "default_inbound": "right",
      "default_line_source": "C11 / C2_Lens2 3-Arm O-D Gates (Outbound/Internal)",
      "default_gates": [
        {
          "arm": "A",
          "line": [
            [
              0.68,
              0.675
            ],
            [
              0.745,
              0.998
            ]
          ],
          "label": "Sea St south (LK066)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.12,
              0.712
            ],
            [
              0.195,
              0.998
            ]
          ],
          "label": "Sea St north (LK069)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.255,
              0.575
            ],
            [
              0.62,
              0.585
            ]
          ],
          "label": "St Paul's Mw (LK067)"
        }
      ],
      "arms": [
        "A",
        "B",
        "C"
      ],
      "arm_labels": {
        "A": "Sea St south (LK066)",
        "B": "Sea St north (LK069)",
        "C": "St Paul's Mw (LK067)"
      },
      "arm_zones": {
        "A": "inside",
        "B": "outside",
        "C": "inside"
      },
      "entry_only_arms": [
        "A"
      ],
      "exit_only_arms": [
        "B",
        "C"
      ],
      "od_movements": {
        "A->B": {
          "id": "M1",
          "type": "outbound"
        },
        "A->C": {
          "id": "M2",
          "type": "internal"
        }
      }
    }
  ],
  "folders": [
    {
      "place_code": "C5",
      "camera_id": "C1",
      "label": "C5 \u2014 Lens 1 (C1 & C11)",
      "url": "https://drive.google.com/drive/folders/1BF1BZlSyTeSqZAwfr9StTO3lpUMuMlAb",
      "count_mode": "both"
    },
    {
      "place_code": "C7",
      "camera_id": "C18",
      "label": "C7 \u2014 Lens 2 (C18)",
      "url": "https://drive.google.com/drive/folders/1I3sP9IAz3dzwJRcHMBe3naXoAwFkY0aq",
      "count_mode": "inbound"
    },
    {
      "place_code": "C9",
      "camera_id": "C36",
      "label": "C9/S6 \u2014 Lens 2 (C36)",
      "url": "https://drive.google.com/drive/folders/1Ibp-cBh5nWHn5xEzR-NWnR6HLK1buHuE",
      "count_mode": "outbound"
    },
    {
      "place_code": "C11",
      "camera_id": "C2",
      "label": "C11 \u2014 Lens 2 (C2)",
      "url": "https://drive.google.com/drive/folders/10hAvpPmpdBDom06GAPwmY_mp6si8nanN",
      "count_mode": "outbound"
    }
  ],
  "videos": [
    {
      "id": "c5_c1_20261217_06_07",
      "dataset": "day1_3",
      "place_code": "C5",
      "place_name": "Old Moor Street / Dam Street",
      "camera_id": "C1",
      "lens": "Lens1",
      "date": "2026-12-17",
      "name": "C1_Lens1_2026-12-17_06-00_to_07-00.mp4",
      "time_slot": "06:00 \u2013 07:00",
      "url": "https://drive.google.com/file/d/1MwcwzyAF7hR71gpEF3tuLPk-FEqTcKsq/view",
      "count_mode": "both",
      "line": [
        [
          0.395,
          0.58
        ],
        [
          0.895,
          0.632
        ]
      ],
      "inbound": "down",
      "line_source": "C5 / C1_Lens1 5-Arm O-D Gates (Inbound/Outbound/Internal/External)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.065,
              0.572
            ],
            [
              0.265,
              0.592
            ]
          ],
          "label": "Dam St west (LK050)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.395,
              0.58
            ],
            [
              0.895,
              0.632
            ]
          ],
          "label": "Saunders Pl north (LK047)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.895,
              0.64
            ],
            [
              0.92,
              0.795
            ]
          ],
          "label": "Old Moor St (LK048)"
        },
        {
          "arm": "D",
          "line": [
            [
              0.92,
              0.805
            ],
            [
              0.715,
              0.925
            ]
          ],
          "label": "Dam St east (LK049)"
        },
        {
          "arm": "E",
          "line": [
            [
              0.095,
              0.61
            ],
            [
              0.115,
              0.905
            ],
            [
              0.695,
              0.925
            ]
          ],
          "label": "Saunders Pl south (LK046)"
        }
      ]
    },
    {
      "id": "c5_c1_20261217_07_08",
      "dataset": "day1_3",
      "place_code": "C5",
      "place_name": "Old Moor Street / Dam Street",
      "camera_id": "C1",
      "lens": "Lens1",
      "date": "2026-12-17",
      "name": "C1_Lens1_2026-12-17_07-00_to_08-00.mp4",
      "time_slot": "07:00 \u2013 08:00",
      "url": "https://drive.google.com/file/d/147jTNt5ZY4rGkfPx78f7pDYgeH7FdzXa/view",
      "count_mode": "both",
      "line": [
        [
          0.395,
          0.58
        ],
        [
          0.895,
          0.632
        ]
      ],
      "inbound": "down",
      "line_source": "C5 / C1_Lens1 5-Arm O-D Gates (Inbound/Outbound/Internal/External)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.065,
              0.572
            ],
            [
              0.265,
              0.592
            ]
          ],
          "label": "Dam St west (LK050)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.395,
              0.58
            ],
            [
              0.895,
              0.632
            ]
          ],
          "label": "Saunders Pl north (LK047)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.895,
              0.64
            ],
            [
              0.92,
              0.795
            ]
          ],
          "label": "Old Moor St (LK048)"
        },
        {
          "arm": "D",
          "line": [
            [
              0.92,
              0.805
            ],
            [
              0.715,
              0.925
            ]
          ],
          "label": "Dam St east (LK049)"
        },
        {
          "arm": "E",
          "line": [
            [
              0.095,
              0.61
            ],
            [
              0.115,
              0.905
            ],
            [
              0.695,
              0.925
            ]
          ],
          "label": "Saunders Pl south (LK046)"
        }
      ]
    },
    {
      "id": "c5_c1_20261217_08_09",
      "dataset": "day1_3",
      "place_code": "C5",
      "place_name": "Old Moor Street / Dam Street",
      "camera_id": "C1",
      "lens": "Lens1",
      "date": "2026-12-17",
      "name": "C1_Lens1_2026-12-17_08-00_to_09-00.mp4",
      "time_slot": "08:00 \u2013 09:00",
      "url": "https://drive.google.com/file/d/1y2Zk8NQ56v2pQ8lEgM0RQV_wg72GPvfO/view",
      "count_mode": "both",
      "line": [
        [
          0.395,
          0.58
        ],
        [
          0.895,
          0.632
        ]
      ],
      "inbound": "down",
      "line_source": "C5 / C1_Lens1 5-Arm O-D Gates (Inbound/Outbound/Internal/External)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.065,
              0.572
            ],
            [
              0.265,
              0.592
            ]
          ],
          "label": "Dam St west (LK050)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.395,
              0.58
            ],
            [
              0.895,
              0.632
            ]
          ],
          "label": "Saunders Pl north (LK047)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.895,
              0.64
            ],
            [
              0.92,
              0.795
            ]
          ],
          "label": "Old Moor St (LK048)"
        },
        {
          "arm": "D",
          "line": [
            [
              0.92,
              0.805
            ],
            [
              0.715,
              0.925
            ]
          ],
          "label": "Dam St east (LK049)"
        },
        {
          "arm": "E",
          "line": [
            [
              0.095,
              0.61
            ],
            [
              0.115,
              0.905
            ],
            [
              0.695,
              0.925
            ]
          ],
          "label": "Saunders Pl south (LK046)"
        }
      ]
    },
    {
      "id": "c5_c1_20261217_09_10",
      "dataset": "day1_3",
      "place_code": "C5",
      "place_name": "Old Moor Street / Dam Street",
      "camera_id": "C1",
      "lens": "Lens1",
      "date": "2026-12-17",
      "name": "C1_Lens1_2026-12-17_09-00_to_10-00.mp4",
      "time_slot": "09:00 \u2013 10:00",
      "url": "https://drive.google.com/file/d/1VxmoCdcv3WyVp-7vtykGDZ97CayNYhMk/view",
      "count_mode": "both",
      "line": [
        [
          0.395,
          0.58
        ],
        [
          0.895,
          0.632
        ]
      ],
      "inbound": "down",
      "line_source": "C5 / C1_Lens1 5-Arm O-D Gates (Inbound/Outbound/Internal/External)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.065,
              0.572
            ],
            [
              0.265,
              0.592
            ]
          ],
          "label": "Dam St west (LK050)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.395,
              0.58
            ],
            [
              0.895,
              0.632
            ]
          ],
          "label": "Saunders Pl north (LK047)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.895,
              0.64
            ],
            [
              0.92,
              0.795
            ]
          ],
          "label": "Old Moor St (LK048)"
        },
        {
          "arm": "D",
          "line": [
            [
              0.92,
              0.805
            ],
            [
              0.715,
              0.925
            ]
          ],
          "label": "Dam St east (LK049)"
        },
        {
          "arm": "E",
          "line": [
            [
              0.095,
              0.61
            ],
            [
              0.115,
              0.905
            ],
            [
              0.695,
              0.925
            ]
          ],
          "label": "Saunders Pl south (LK046)"
        }
      ]
    },
    {
      "id": "c5_c1_20261217_10_11",
      "dataset": "day1_3",
      "place_code": "C5",
      "place_name": "Old Moor Street / Dam Street",
      "camera_id": "C1",
      "lens": "Lens1",
      "date": "2026-12-17",
      "name": "C1_Lens1_2026-12-17_10-00_to_11-00.mp4",
      "time_slot": "10:00 \u2013 11:00",
      "url": "https://drive.google.com/file/d/1ki22EnMmYohfppA8V1i8CktPvRa6Fazg/view",
      "count_mode": "both",
      "line": [
        [
          0.395,
          0.58
        ],
        [
          0.895,
          0.632
        ]
      ],
      "inbound": "down",
      "line_source": "C5 / C1_Lens1 5-Arm O-D Gates (Inbound/Outbound/Internal/External)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.065,
              0.572
            ],
            [
              0.265,
              0.592
            ]
          ],
          "label": "Dam St west (LK050)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.395,
              0.58
            ],
            [
              0.895,
              0.632
            ]
          ],
          "label": "Saunders Pl north (LK047)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.895,
              0.64
            ],
            [
              0.92,
              0.795
            ]
          ],
          "label": "Old Moor St (LK048)"
        },
        {
          "arm": "D",
          "line": [
            [
              0.92,
              0.805
            ],
            [
              0.715,
              0.925
            ]
          ],
          "label": "Dam St east (LK049)"
        },
        {
          "arm": "E",
          "line": [
            [
              0.095,
              0.61
            ],
            [
              0.115,
              0.905
            ],
            [
              0.695,
              0.925
            ]
          ],
          "label": "Saunders Pl south (LK046)"
        }
      ]
    },
    {
      "id": "c5_c1_20261217_11_12",
      "dataset": "day1_3",
      "place_code": "C5",
      "place_name": "Old Moor Street / Dam Street",
      "camera_id": "C1",
      "lens": "Lens1",
      "date": "2026-12-17",
      "name": "C1_Lens1_2026-12-17_11-00_to_12-00.mp4",
      "time_slot": "11:00 \u2013 12:00",
      "url": "https://drive.google.com/file/d/1igbEisb3vaFzCEA6DPu6Y6lZpgLjiCA6/view",
      "count_mode": "both",
      "line": [
        [
          0.395,
          0.58
        ],
        [
          0.895,
          0.632
        ]
      ],
      "inbound": "down",
      "line_source": "C5 / C1_Lens1 5-Arm O-D Gates (Inbound/Outbound/Internal/External)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.065,
              0.572
            ],
            [
              0.265,
              0.592
            ]
          ],
          "label": "Dam St west (LK050)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.395,
              0.58
            ],
            [
              0.895,
              0.632
            ]
          ],
          "label": "Saunders Pl north (LK047)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.895,
              0.64
            ],
            [
              0.92,
              0.795
            ]
          ],
          "label": "Old Moor St (LK048)"
        },
        {
          "arm": "D",
          "line": [
            [
              0.92,
              0.805
            ],
            [
              0.715,
              0.925
            ]
          ],
          "label": "Dam St east (LK049)"
        },
        {
          "arm": "E",
          "line": [
            [
              0.095,
              0.61
            ],
            [
              0.115,
              0.905
            ],
            [
              0.695,
              0.925
            ]
          ],
          "label": "Saunders Pl south (LK046)"
        }
      ]
    },
    {
      "id": "c5_c1_20261217_12_13",
      "dataset": "day1_3",
      "place_code": "C5",
      "place_name": "Old Moor Street / Dam Street",
      "camera_id": "C1",
      "lens": "Lens1",
      "date": "2026-12-17",
      "name": "C1_Lens1_2026-12-17_12-00_to_13-00.mp4",
      "time_slot": "12:00 \u2013 13:00",
      "url": "https://drive.google.com/file/d/1LKaEhK1QqYCwbyuY0a_9yDiM-AhdQ41X/view",
      "count_mode": "both",
      "line": [
        [
          0.395,
          0.58
        ],
        [
          0.895,
          0.632
        ]
      ],
      "inbound": "down",
      "line_source": "C5 / C1_Lens1 5-Arm O-D Gates (Inbound/Outbound/Internal/External)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.065,
              0.572
            ],
            [
              0.265,
              0.592
            ]
          ],
          "label": "Dam St west (LK050)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.395,
              0.58
            ],
            [
              0.895,
              0.632
            ]
          ],
          "label": "Saunders Pl north (LK047)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.895,
              0.64
            ],
            [
              0.92,
              0.795
            ]
          ],
          "label": "Old Moor St (LK048)"
        },
        {
          "arm": "D",
          "line": [
            [
              0.92,
              0.805
            ],
            [
              0.715,
              0.925
            ]
          ],
          "label": "Dam St east (LK049)"
        },
        {
          "arm": "E",
          "line": [
            [
              0.095,
              0.61
            ],
            [
              0.115,
              0.905
            ],
            [
              0.695,
              0.925
            ]
          ],
          "label": "Saunders Pl south (LK046)"
        }
      ]
    },
    {
      "id": "c5_c1_20261217_13_14",
      "dataset": "day1_3",
      "place_code": "C5",
      "place_name": "Old Moor Street / Dam Street",
      "camera_id": "C1",
      "lens": "Lens1",
      "date": "2026-12-17",
      "name": "C1_Lens1_2026-12-17_13-00_to_14-00.mp4",
      "time_slot": "13:00 \u2013 14:00",
      "url": "https://drive.google.com/file/d/1DD0Rq_XpY0UydX8y1qnObCnRMDaNSxLv/view",
      "count_mode": "both",
      "line": [
        [
          0.395,
          0.58
        ],
        [
          0.895,
          0.632
        ]
      ],
      "inbound": "down",
      "line_source": "C5 / C1_Lens1 5-Arm O-D Gates (Inbound/Outbound/Internal/External)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.065,
              0.572
            ],
            [
              0.265,
              0.592
            ]
          ],
          "label": "Dam St west (LK050)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.395,
              0.58
            ],
            [
              0.895,
              0.632
            ]
          ],
          "label": "Saunders Pl north (LK047)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.895,
              0.64
            ],
            [
              0.92,
              0.795
            ]
          ],
          "label": "Old Moor St (LK048)"
        },
        {
          "arm": "D",
          "line": [
            [
              0.92,
              0.805
            ],
            [
              0.715,
              0.925
            ]
          ],
          "label": "Dam St east (LK049)"
        },
        {
          "arm": "E",
          "line": [
            [
              0.095,
              0.61
            ],
            [
              0.115,
              0.905
            ],
            [
              0.695,
              0.925
            ]
          ],
          "label": "Saunders Pl south (LK046)"
        }
      ]
    },
    {
      "id": "c5_c1_20261217_14_15",
      "dataset": "day1_3",
      "place_code": "C5",
      "place_name": "Old Moor Street / Dam Street",
      "camera_id": "C1",
      "lens": "Lens1",
      "date": "2026-12-17",
      "name": "C1_Lens1_2026-12-17_14-00_to_15-00.mp4",
      "time_slot": "14:00 \u2013 15:00",
      "url": "https://drive.google.com/file/d/14oEukbXPEXuOr7U6tzjvgGFeoDFuSQHa/view",
      "count_mode": "both",
      "line": [
        [
          0.395,
          0.58
        ],
        [
          0.895,
          0.632
        ]
      ],
      "inbound": "down",
      "line_source": "C5 / C1_Lens1 5-Arm O-D Gates (Inbound/Outbound/Internal/External)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.065,
              0.572
            ],
            [
              0.265,
              0.592
            ]
          ],
          "label": "Dam St west (LK050)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.395,
              0.58
            ],
            [
              0.895,
              0.632
            ]
          ],
          "label": "Saunders Pl north (LK047)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.895,
              0.64
            ],
            [
              0.92,
              0.795
            ]
          ],
          "label": "Old Moor St (LK048)"
        },
        {
          "arm": "D",
          "line": [
            [
              0.92,
              0.805
            ],
            [
              0.715,
              0.925
            ]
          ],
          "label": "Dam St east (LK049)"
        },
        {
          "arm": "E",
          "line": [
            [
              0.095,
              0.61
            ],
            [
              0.115,
              0.905
            ],
            [
              0.695,
              0.925
            ]
          ],
          "label": "Saunders Pl south (LK046)"
        }
      ]
    },
    {
      "id": "c5_c1_20261217_15_16",
      "dataset": "day1_3",
      "place_code": "C5",
      "place_name": "Old Moor Street / Dam Street",
      "camera_id": "C1",
      "lens": "Lens1",
      "date": "2026-12-17",
      "name": "C1_Lens1_2026-12-17_15-00_to_16-00.mp4",
      "time_slot": "15:00 \u2013 16:00",
      "url": "https://drive.google.com/file/d/1HRscF2NVmxn_Y-CdWaxhfiziXImE4qAO/view",
      "count_mode": "both",
      "line": [
        [
          0.395,
          0.58
        ],
        [
          0.895,
          0.632
        ]
      ],
      "inbound": "down",
      "line_source": "C5 / C1_Lens1 5-Arm O-D Gates (Inbound/Outbound/Internal/External)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.065,
              0.572
            ],
            [
              0.265,
              0.592
            ]
          ],
          "label": "Dam St west (LK050)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.395,
              0.58
            ],
            [
              0.895,
              0.632
            ]
          ],
          "label": "Saunders Pl north (LK047)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.895,
              0.64
            ],
            [
              0.92,
              0.795
            ]
          ],
          "label": "Old Moor St (LK048)"
        },
        {
          "arm": "D",
          "line": [
            [
              0.92,
              0.805
            ],
            [
              0.715,
              0.925
            ]
          ],
          "label": "Dam St east (LK049)"
        },
        {
          "arm": "E",
          "line": [
            [
              0.095,
              0.61
            ],
            [
              0.115,
              0.905
            ],
            [
              0.695,
              0.925
            ]
          ],
          "label": "Saunders Pl south (LK046)"
        }
      ]
    },
    {
      "id": "c5_c1_20261217_16_17",
      "dataset": "day1_3",
      "place_code": "C5",
      "place_name": "Old Moor Street / Dam Street",
      "camera_id": "C1",
      "lens": "Lens1",
      "date": "2026-12-17",
      "name": "C1_Lens1_2026-12-17_16-00_to_17-00.mp4",
      "time_slot": "16:00 \u2013 17:00",
      "url": "https://drive.google.com/file/d/1CLj0ev0tEZ3s0sEFeq4_YH5VW4FMaTHQ/view",
      "count_mode": "both",
      "line": [
        [
          0.395,
          0.58
        ],
        [
          0.895,
          0.632
        ]
      ],
      "inbound": "down",
      "line_source": "C5 / C1_Lens1 5-Arm O-D Gates (Inbound/Outbound/Internal/External)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.065,
              0.572
            ],
            [
              0.265,
              0.592
            ]
          ],
          "label": "Dam St west (LK050)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.395,
              0.58
            ],
            [
              0.895,
              0.632
            ]
          ],
          "label": "Saunders Pl north (LK047)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.895,
              0.64
            ],
            [
              0.92,
              0.795
            ]
          ],
          "label": "Old Moor St (LK048)"
        },
        {
          "arm": "D",
          "line": [
            [
              0.92,
              0.805
            ],
            [
              0.715,
              0.925
            ]
          ],
          "label": "Dam St east (LK049)"
        },
        {
          "arm": "E",
          "line": [
            [
              0.095,
              0.61
            ],
            [
              0.115,
              0.905
            ],
            [
              0.695,
              0.925
            ]
          ],
          "label": "Saunders Pl south (LK046)"
        }
      ]
    },
    {
      "id": "c5_c1_20261217_17_18",
      "dataset": "day1_3",
      "place_code": "C5",
      "place_name": "Old Moor Street / Dam Street",
      "camera_id": "C1",
      "lens": "Lens1",
      "date": "2026-12-17",
      "name": "C1_Lens1_2026-12-17_17-00_to_18-00.mp4",
      "time_slot": "17:00 \u2013 18:00",
      "url": "https://drive.google.com/file/d/1oDnxDYMdR8TeKWGJr6bNwDJoWAqtF3o8/view",
      "count_mode": "both",
      "line": [
        [
          0.395,
          0.58
        ],
        [
          0.895,
          0.632
        ]
      ],
      "inbound": "down",
      "line_source": "C5 / C1_Lens1 5-Arm O-D Gates (Inbound/Outbound/Internal/External)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.065,
              0.572
            ],
            [
              0.265,
              0.592
            ]
          ],
          "label": "Dam St west (LK050)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.395,
              0.58
            ],
            [
              0.895,
              0.632
            ]
          ],
          "label": "Saunders Pl north (LK047)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.895,
              0.64
            ],
            [
              0.92,
              0.795
            ]
          ],
          "label": "Old Moor St (LK048)"
        },
        {
          "arm": "D",
          "line": [
            [
              0.92,
              0.805
            ],
            [
              0.715,
              0.925
            ]
          ],
          "label": "Dam St east (LK049)"
        },
        {
          "arm": "E",
          "line": [
            [
              0.095,
              0.61
            ],
            [
              0.115,
              0.905
            ],
            [
              0.695,
              0.925
            ]
          ],
          "label": "Saunders Pl south (LK046)"
        }
      ]
    },
    {
      "id": "c5_c1_20261217_18_19",
      "dataset": "day1_3",
      "place_code": "C5",
      "place_name": "Old Moor Street / Dam Street",
      "camera_id": "C1",
      "lens": "Lens1",
      "date": "2026-12-17",
      "name": "C1_Lens1_2026-12-17_18-00_to_19-00.mp4",
      "time_slot": "18:00 \u2013 19:00",
      "url": "https://drive.google.com/file/d/1WW7X64ySozkniLz_JzU7I-7xZl8j5xfh/view",
      "count_mode": "both",
      "line": [
        [
          0.395,
          0.58
        ],
        [
          0.895,
          0.632
        ]
      ],
      "inbound": "down",
      "line_source": "C5 / C1_Lens1 5-Arm O-D Gates (Inbound/Outbound/Internal/External)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.065,
              0.572
            ],
            [
              0.265,
              0.592
            ]
          ],
          "label": "Dam St west (LK050)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.395,
              0.58
            ],
            [
              0.895,
              0.632
            ]
          ],
          "label": "Saunders Pl north (LK047)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.895,
              0.64
            ],
            [
              0.92,
              0.795
            ]
          ],
          "label": "Old Moor St (LK048)"
        },
        {
          "arm": "D",
          "line": [
            [
              0.92,
              0.805
            ],
            [
              0.715,
              0.925
            ]
          ],
          "label": "Dam St east (LK049)"
        },
        {
          "arm": "E",
          "line": [
            [
              0.095,
              0.61
            ],
            [
              0.115,
              0.905
            ],
            [
              0.695,
              0.925
            ]
          ],
          "label": "Saunders Pl south (LK046)"
        }
      ]
    },
    {
      "id": "c5_c1_20261217_19_20",
      "dataset": "day1_3",
      "place_code": "C5",
      "place_name": "Old Moor Street / Dam Street",
      "camera_id": "C1",
      "lens": "Lens1",
      "date": "2026-12-17",
      "name": "C1_Lens1_2026-12-17_19-00_to_20-00.mp4",
      "time_slot": "19:00 \u2013 20:00",
      "url": "https://drive.google.com/file/d/1i9q310IsXT_RNLf_ZUmoytLKDMGdoEit/view",
      "count_mode": "both",
      "line": [
        [
          0.395,
          0.58
        ],
        [
          0.895,
          0.632
        ]
      ],
      "inbound": "down",
      "line_source": "C5 / C1_Lens1 5-Arm O-D Gates (Inbound/Outbound/Internal/External)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.065,
              0.572
            ],
            [
              0.265,
              0.592
            ]
          ],
          "label": "Dam St west (LK050)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.395,
              0.58
            ],
            [
              0.895,
              0.632
            ]
          ],
          "label": "Saunders Pl north (LK047)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.895,
              0.64
            ],
            [
              0.92,
              0.795
            ]
          ],
          "label": "Old Moor St (LK048)"
        },
        {
          "arm": "D",
          "line": [
            [
              0.92,
              0.805
            ],
            [
              0.715,
              0.925
            ]
          ],
          "label": "Dam St east (LK049)"
        },
        {
          "arm": "E",
          "line": [
            [
              0.095,
              0.61
            ],
            [
              0.115,
              0.905
            ],
            [
              0.695,
              0.925
            ]
          ],
          "label": "Saunders Pl south (LK046)"
        }
      ]
    },
    {
      "id": "c5_c11_20261217_06_07",
      "dataset": "day1_3",
      "place_code": "C5",
      "place_name": "Old Moor Street / Dam Street",
      "camera_id": "C11",
      "lens": "Lens1",
      "date": "2026-12-17",
      "name": "C11_Lens1_2026-12-17_06-00_to_07-00.mp4",
      "time_slot": "06:00 \u2013 07:00",
      "url": "https://drive.google.com/file/d/13ZyacBfHxmkdjZ9DU1HAuqoYc2IAvFNr/view",
      "count_mode": "both",
      "line": null,
      "inbound": "down",
      "line_source": "",
      "gates": []
    },
    {
      "id": "c5_c11_20261217_07_08",
      "dataset": "day1_3",
      "place_code": "C5",
      "place_name": "Old Moor Street / Dam Street",
      "camera_id": "C11",
      "lens": "Lens1",
      "date": "2026-12-17",
      "name": "C11_Lens1_2026-12-17_07-00_to_08-00.mp4",
      "time_slot": "07:00 \u2013 08:00",
      "url": "https://drive.google.com/file/d/1cMRQo0aX-v1fAvILktDxyqEf7iso1HTF/view",
      "count_mode": "both",
      "line": null,
      "inbound": "down",
      "line_source": "",
      "gates": []
    },
    {
      "id": "c5_c11_20261217_08_09",
      "dataset": "day1_3",
      "place_code": "C5",
      "place_name": "Old Moor Street / Dam Street",
      "camera_id": "C11",
      "lens": "Lens1",
      "date": "2026-12-17",
      "name": "C11_Lens1_2026-12-17_08-00_to_09-00.mp4",
      "time_slot": "08:00 \u2013 09:00",
      "url": "https://drive.google.com/file/d/1nwvKbhRqoKlQAtTtkMlfwMr-_xTSNXZu/view",
      "count_mode": "both",
      "line": null,
      "inbound": "down",
      "line_source": "",
      "gates": []
    },
    {
      "id": "c5_c11_20261217_09_10",
      "dataset": "day1_3",
      "place_code": "C5",
      "place_name": "Old Moor Street / Dam Street",
      "camera_id": "C11",
      "lens": "Lens1",
      "date": "2026-12-17",
      "name": "C11_Lens1_2026-12-17_09-00_to_10-00.mp4",
      "time_slot": "09:00 \u2013 10:00",
      "url": "https://drive.google.com/file/d/1wlz18Eon_CVe89YJBYsuA3wwm-nlTyW2/view",
      "count_mode": "both",
      "line": null,
      "inbound": "down",
      "line_source": "",
      "gates": []
    },
    {
      "id": "c5_c11_20261217_10_11",
      "dataset": "day1_3",
      "place_code": "C5",
      "place_name": "Old Moor Street / Dam Street",
      "camera_id": "C11",
      "lens": "Lens1",
      "date": "2026-12-17",
      "name": "C11_Lens1_2026-12-17_10-00_to_11-00.mp4",
      "time_slot": "10:00 \u2013 11:00",
      "url": "https://drive.google.com/file/d/18hsEZdfxoJELdQtCLVrY1DOIWPz1pXCY/view",
      "count_mode": "both",
      "line": null,
      "inbound": "down",
      "line_source": "",
      "gates": []
    },
    {
      "id": "c5_c11_20261217_11_12",
      "dataset": "day1_3",
      "place_code": "C5",
      "place_name": "Old Moor Street / Dam Street",
      "camera_id": "C11",
      "lens": "Lens1",
      "date": "2026-12-17",
      "name": "C11_Lens1_2026-12-17_11-00_to_12-00.mp4",
      "time_slot": "11:00 \u2013 12:00",
      "url": "https://drive.google.com/file/d/1GOk6HA2TrPu3Vz7f1CE5LjKnBj6b61N2/view",
      "count_mode": "both",
      "line": null,
      "inbound": "down",
      "line_source": "",
      "gates": []
    },
    {
      "id": "c5_c11_20261217_12_13",
      "dataset": "day1_3",
      "place_code": "C5",
      "place_name": "Old Moor Street / Dam Street",
      "camera_id": "C11",
      "lens": "Lens1",
      "date": "2026-12-17",
      "name": "C11_Lens1_2026-12-17_12-00_to_13-00.mp4",
      "time_slot": "12:00 \u2013 13:00",
      "url": "https://drive.google.com/file/d/1apxXpWAEOzG2L_6p0sj3yoTuQBCSSMGz/view",
      "count_mode": "both",
      "line": null,
      "inbound": "down",
      "line_source": "",
      "gates": []
    },
    {
      "id": "c5_c11_20261217_13_14",
      "dataset": "day1_3",
      "place_code": "C5",
      "place_name": "Old Moor Street / Dam Street",
      "camera_id": "C11",
      "lens": "Lens1",
      "date": "2026-12-17",
      "name": "C11_Lens1_2026-12-17_13-00_to_14-00.mp4",
      "time_slot": "13:00 \u2013 14:00",
      "url": "https://drive.google.com/file/d/1HPTs2y5MvHTGPsO1bN5ZYa0m-inx84nE/view",
      "count_mode": "both",
      "line": null,
      "inbound": "down",
      "line_source": "",
      "gates": []
    },
    {
      "id": "c5_c11_20261217_14_15",
      "dataset": "day1_3",
      "place_code": "C5",
      "place_name": "Old Moor Street / Dam Street",
      "camera_id": "C11",
      "lens": "Lens1",
      "date": "2026-12-17",
      "name": "C11_Lens1_2026-12-17_14-00_to_15-00.mp4",
      "time_slot": "14:00 \u2013 15:00",
      "url": "https://drive.google.com/file/d/1SiSeuqSh0wqYl6kypwYSYzgtAt4jbShy/view",
      "count_mode": "both",
      "line": null,
      "inbound": "down",
      "line_source": "",
      "gates": []
    },
    {
      "id": "c5_c11_20261217_15_16",
      "dataset": "day1_3",
      "place_code": "C5",
      "place_name": "Old Moor Street / Dam Street",
      "camera_id": "C11",
      "lens": "Lens1",
      "date": "2026-12-17",
      "name": "C11_Lens1_2026-12-17_15-00_to_16-00.mp4",
      "time_slot": "15:00 \u2013 16:00",
      "url": "https://drive.google.com/file/d/1FArEdt70QXLXVjSedjZfyYulk5ygQkb3/view",
      "count_mode": "both",
      "line": null,
      "inbound": "down",
      "line_source": "",
      "gates": []
    },
    {
      "id": "c5_c11_20261217_16_17",
      "dataset": "day1_3",
      "place_code": "C5",
      "place_name": "Old Moor Street / Dam Street",
      "camera_id": "C11",
      "lens": "Lens1",
      "date": "2026-12-17",
      "name": "C11_Lens1_2026-12-17_16-00_to_17-00.mp4",
      "time_slot": "16:00 \u2013 17:00",
      "url": "https://drive.google.com/file/d/1xg6iI3F7-Y7p0tpf2-ZASFryj_oxbgAZ/view",
      "count_mode": "both",
      "line": null,
      "inbound": "down",
      "line_source": "",
      "gates": []
    },
    {
      "id": "c5_c11_20261217_17_18",
      "dataset": "day1_3",
      "place_code": "C5",
      "place_name": "Old Moor Street / Dam Street",
      "camera_id": "C11",
      "lens": "Lens1",
      "date": "2026-12-17",
      "name": "C11_Lens1_2026-12-17_17-00_to_18-00.mp4",
      "time_slot": "17:00 \u2013 18:00",
      "url": "https://drive.google.com/file/d/1mAyLpMZwCacNCg1JhO5qJ4wiBz36-K5Y/view",
      "count_mode": "both",
      "line": null,
      "inbound": "down",
      "line_source": "",
      "gates": []
    },
    {
      "id": "c5_c11_20261217_18_19",
      "dataset": "day1_3",
      "place_code": "C5",
      "place_name": "Old Moor Street / Dam Street",
      "camera_id": "C11",
      "lens": "Lens1",
      "date": "2026-12-17",
      "name": "C11_Lens1_2026-12-17_18-00_to_19-00.mp4",
      "time_slot": "18:00 \u2013 19:00",
      "url": "https://drive.google.com/file/d/1lbSWsyRtnut63N7wgvxx6ktRpihPZmyy/view",
      "count_mode": "both",
      "line": null,
      "inbound": "down",
      "line_source": "",
      "gates": []
    },
    {
      "id": "c7_c18_20261217_06_07",
      "dataset": "day1_3",
      "place_code": "C7",
      "place_name": "Central Road / Saunders Place",
      "camera_id": "C18",
      "lens": "Lens2",
      "date": "2026-12-17",
      "name": "C18_Lens2_2026-12-17_06-00_to_07-00.mp4",
      "time_slot": "06:00 \u2013 07:00",
      "url": "https://drive.google.com/file/d/1d-x1HjDgy5mTbq7HHLvNvQ_VDDkIXue9/view",
      "count_mode": "inbound",
      "line": [
        [
          0.06,
          0.61
        ],
        [
          0.555,
          0.535
        ]
      ],
      "inbound": "down",
      "line_source": "C7 / C18_Lens2 3-Arm O-D Gates (Inbound/Internal)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.06,
              0.61
            ],
            [
              0.555,
              0.535
            ]
          ],
          "label": "Central Rd east (LK054)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.79,
              0.488
            ],
            [
              0.985,
              0.642
            ]
          ],
          "label": "Saunders Pl (LK051)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.125,
              0.905
            ],
            [
              0.98,
              0.765
            ]
          ],
          "label": "Central Rd west (LK033)"
        }
      ]
    },
    {
      "id": "c7_c18_20261217_07_08",
      "dataset": "day1_3",
      "place_code": "C7",
      "place_name": "Central Road / Saunders Place",
      "camera_id": "C18",
      "lens": "Lens2",
      "date": "2026-12-17",
      "name": "C18_Lens2_2026-12-17_07-00_to_08-00.mp4",
      "time_slot": "07:00 \u2013 08:00",
      "url": "https://drive.google.com/file/d/1wgBz1XA8nrcPP5uGxaEejKZuKqDYKwwX/view",
      "count_mode": "inbound",
      "line": [
        [
          0.06,
          0.61
        ],
        [
          0.555,
          0.535
        ]
      ],
      "inbound": "down",
      "line_source": "C7 / C18_Lens2 3-Arm O-D Gates (Inbound/Internal)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.06,
              0.61
            ],
            [
              0.555,
              0.535
            ]
          ],
          "label": "Central Rd east (LK054)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.79,
              0.488
            ],
            [
              0.985,
              0.642
            ]
          ],
          "label": "Saunders Pl (LK051)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.125,
              0.905
            ],
            [
              0.98,
              0.765
            ]
          ],
          "label": "Central Rd west (LK033)"
        }
      ]
    },
    {
      "id": "c7_c18_20261217_08_09",
      "dataset": "day1_3",
      "place_code": "C7",
      "place_name": "Central Road / Saunders Place",
      "camera_id": "C18",
      "lens": "Lens2",
      "date": "2026-12-17",
      "name": "C18_Lens2_2026-12-17_08-00_to_09-00.mp4",
      "time_slot": "08:00 \u2013 09:00",
      "url": "https://drive.google.com/file/d/1CnL07qhsPdhsuyeHeWlQbC5kbEEeQ4dN/view",
      "count_mode": "inbound",
      "line": [
        [
          0.06,
          0.61
        ],
        [
          0.555,
          0.535
        ]
      ],
      "inbound": "down",
      "line_source": "C7 / C18_Lens2 3-Arm O-D Gates (Inbound/Internal)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.06,
              0.61
            ],
            [
              0.555,
              0.535
            ]
          ],
          "label": "Central Rd east (LK054)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.79,
              0.488
            ],
            [
              0.985,
              0.642
            ]
          ],
          "label": "Saunders Pl (LK051)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.125,
              0.905
            ],
            [
              0.98,
              0.765
            ]
          ],
          "label": "Central Rd west (LK033)"
        }
      ]
    },
    {
      "id": "c7_c18_20261217_09_10",
      "dataset": "day1_3",
      "place_code": "C7",
      "place_name": "Central Road / Saunders Place",
      "camera_id": "C18",
      "lens": "Lens2",
      "date": "2026-12-17",
      "name": "C18_Lens2_2026-12-17_09-00_to_10-00.mp4",
      "time_slot": "09:00 \u2013 10:00",
      "url": "https://drive.google.com/file/d/14CN3yV-mgYDb1R8yhC7ZP_7cRqfzm1q_/view",
      "count_mode": "inbound",
      "line": [
        [
          0.06,
          0.61
        ],
        [
          0.555,
          0.535
        ]
      ],
      "inbound": "down",
      "line_source": "C7 / C18_Lens2 3-Arm O-D Gates (Inbound/Internal)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.06,
              0.61
            ],
            [
              0.555,
              0.535
            ]
          ],
          "label": "Central Rd east (LK054)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.79,
              0.488
            ],
            [
              0.985,
              0.642
            ]
          ],
          "label": "Saunders Pl (LK051)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.125,
              0.905
            ],
            [
              0.98,
              0.765
            ]
          ],
          "label": "Central Rd west (LK033)"
        }
      ]
    },
    {
      "id": "c7_c18_20261217_10_11",
      "dataset": "day1_3",
      "place_code": "C7",
      "place_name": "Central Road / Saunders Place",
      "camera_id": "C18",
      "lens": "Lens2",
      "date": "2026-12-17",
      "name": "C18_Lens2_2026-12-17_10-00_to_11-00.mp4",
      "time_slot": "10:00 \u2013 11:00",
      "url": "https://drive.google.com/file/d/1eJKtO8eRDCDoAl5y9SbSBe1sYKOujDtR/view",
      "count_mode": "inbound",
      "line": [
        [
          0.06,
          0.61
        ],
        [
          0.555,
          0.535
        ]
      ],
      "inbound": "down",
      "line_source": "C7 / C18_Lens2 3-Arm O-D Gates (Inbound/Internal)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.06,
              0.61
            ],
            [
              0.555,
              0.535
            ]
          ],
          "label": "Central Rd east (LK054)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.79,
              0.488
            ],
            [
              0.985,
              0.642
            ]
          ],
          "label": "Saunders Pl (LK051)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.125,
              0.905
            ],
            [
              0.98,
              0.765
            ]
          ],
          "label": "Central Rd west (LK033)"
        }
      ]
    },
    {
      "id": "c7_c18_20261217_11_12",
      "dataset": "day1_3",
      "place_code": "C7",
      "place_name": "Central Road / Saunders Place",
      "camera_id": "C18",
      "lens": "Lens2",
      "date": "2026-12-17",
      "name": "C18_Lens2_2026-12-17_11-00_to_12-00.mp4",
      "time_slot": "11:00 \u2013 12:00",
      "url": "https://drive.google.com/file/d/1bPJTmjiSNFDN1FBPxDSud6BXeu1rjuvG/view",
      "count_mode": "inbound",
      "line": [
        [
          0.06,
          0.61
        ],
        [
          0.555,
          0.535
        ]
      ],
      "inbound": "down",
      "line_source": "C7 / C18_Lens2 3-Arm O-D Gates (Inbound/Internal)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.06,
              0.61
            ],
            [
              0.555,
              0.535
            ]
          ],
          "label": "Central Rd east (LK054)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.79,
              0.488
            ],
            [
              0.985,
              0.642
            ]
          ],
          "label": "Saunders Pl (LK051)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.125,
              0.905
            ],
            [
              0.98,
              0.765
            ]
          ],
          "label": "Central Rd west (LK033)"
        }
      ]
    },
    {
      "id": "c7_c18_20261217_12_13",
      "dataset": "day1_3",
      "place_code": "C7",
      "place_name": "Central Road / Saunders Place",
      "camera_id": "C18",
      "lens": "Lens2",
      "date": "2026-12-17",
      "name": "C18_Lens2_2026-12-17_12-00_to_13-00.mp4",
      "time_slot": "12:00 \u2013 13:00",
      "url": "https://drive.google.com/file/d/1XYKuNpwBEmSOQMaAYjlEuyQ-ZSNm84Lz/view",
      "count_mode": "inbound",
      "line": [
        [
          0.06,
          0.61
        ],
        [
          0.555,
          0.535
        ]
      ],
      "inbound": "down",
      "line_source": "C7 / C18_Lens2 3-Arm O-D Gates (Inbound/Internal)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.06,
              0.61
            ],
            [
              0.555,
              0.535
            ]
          ],
          "label": "Central Rd east (LK054)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.79,
              0.488
            ],
            [
              0.985,
              0.642
            ]
          ],
          "label": "Saunders Pl (LK051)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.125,
              0.905
            ],
            [
              0.98,
              0.765
            ]
          ],
          "label": "Central Rd west (LK033)"
        }
      ]
    },
    {
      "id": "c7_c18_20261217_13_14",
      "dataset": "day1_3",
      "place_code": "C7",
      "place_name": "Central Road / Saunders Place",
      "camera_id": "C18",
      "lens": "Lens2",
      "date": "2026-12-17",
      "name": "C18_Lens2_2026-12-17_13-00_to_14-00.mp4",
      "time_slot": "13:00 \u2013 14:00",
      "url": "https://drive.google.com/file/d/103dSmjO1O2xrcwpQaHDWT8Q71J47W3WJ/view",
      "count_mode": "inbound",
      "line": [
        [
          0.06,
          0.61
        ],
        [
          0.555,
          0.535
        ]
      ],
      "inbound": "down",
      "line_source": "C7 / C18_Lens2 3-Arm O-D Gates (Inbound/Internal)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.06,
              0.61
            ],
            [
              0.555,
              0.535
            ]
          ],
          "label": "Central Rd east (LK054)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.79,
              0.488
            ],
            [
              0.985,
              0.642
            ]
          ],
          "label": "Saunders Pl (LK051)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.125,
              0.905
            ],
            [
              0.98,
              0.765
            ]
          ],
          "label": "Central Rd west (LK033)"
        }
      ]
    },
    {
      "id": "c7_c18_20261217_14_15",
      "dataset": "day1_3",
      "place_code": "C7",
      "place_name": "Central Road / Saunders Place",
      "camera_id": "C18",
      "lens": "Lens2",
      "date": "2026-12-17",
      "name": "C18_Lens2_2026-12-17_14-00_to_15-00.mp4",
      "time_slot": "14:00 \u2013 15:00",
      "url": "https://drive.google.com/file/d/1yidq0P7ZXdvCLZ7z4WDkluaOyDAR3H60/view",
      "count_mode": "inbound",
      "line": [
        [
          0.06,
          0.61
        ],
        [
          0.555,
          0.535
        ]
      ],
      "inbound": "down",
      "line_source": "C7 / C18_Lens2 3-Arm O-D Gates (Inbound/Internal)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.06,
              0.61
            ],
            [
              0.555,
              0.535
            ]
          ],
          "label": "Central Rd east (LK054)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.79,
              0.488
            ],
            [
              0.985,
              0.642
            ]
          ],
          "label": "Saunders Pl (LK051)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.125,
              0.905
            ],
            [
              0.98,
              0.765
            ]
          ],
          "label": "Central Rd west (LK033)"
        }
      ]
    },
    {
      "id": "c7_c18_20261217_15_16",
      "dataset": "day1_3",
      "place_code": "C7",
      "place_name": "Central Road / Saunders Place",
      "camera_id": "C18",
      "lens": "Lens2",
      "date": "2026-12-17",
      "name": "C18_Lens2_2026-12-17_15-00_to_16-00.mp4",
      "time_slot": "15:00 \u2013 16:00",
      "url": "https://drive.google.com/file/d/1hwLfw337j8YXEpOrrjGtWIsAF_PiTXwQ/view",
      "count_mode": "inbound",
      "line": [
        [
          0.06,
          0.61
        ],
        [
          0.555,
          0.535
        ]
      ],
      "inbound": "down",
      "line_source": "C7 / C18_Lens2 3-Arm O-D Gates (Inbound/Internal)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.06,
              0.61
            ],
            [
              0.555,
              0.535
            ]
          ],
          "label": "Central Rd east (LK054)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.79,
              0.488
            ],
            [
              0.985,
              0.642
            ]
          ],
          "label": "Saunders Pl (LK051)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.125,
              0.905
            ],
            [
              0.98,
              0.765
            ]
          ],
          "label": "Central Rd west (LK033)"
        }
      ]
    },
    {
      "id": "c7_c18_20261217_16_17",
      "dataset": "day1_3",
      "place_code": "C7",
      "place_name": "Central Road / Saunders Place",
      "camera_id": "C18",
      "lens": "Lens2",
      "date": "2026-12-17",
      "name": "C18_Lens2_2026-12-17_16-00_to_17-00.mp4",
      "time_slot": "16:00 \u2013 17:00",
      "url": "https://drive.google.com/file/d/1DxmtIVrKElVAky9BbGX9OBW_q_qmYrQu/view",
      "count_mode": "inbound",
      "line": [
        [
          0.06,
          0.61
        ],
        [
          0.555,
          0.535
        ]
      ],
      "inbound": "down",
      "line_source": "C7 / C18_Lens2 3-Arm O-D Gates (Inbound/Internal)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.06,
              0.61
            ],
            [
              0.555,
              0.535
            ]
          ],
          "label": "Central Rd east (LK054)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.79,
              0.488
            ],
            [
              0.985,
              0.642
            ]
          ],
          "label": "Saunders Pl (LK051)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.125,
              0.905
            ],
            [
              0.98,
              0.765
            ]
          ],
          "label": "Central Rd west (LK033)"
        }
      ]
    },
    {
      "id": "c7_c18_20261217_17_18",
      "dataset": "day1_3",
      "place_code": "C7",
      "place_name": "Central Road / Saunders Place",
      "camera_id": "C18",
      "lens": "Lens2",
      "date": "2026-12-17",
      "name": "C18_Lens2_2026-12-17_17-00_to_18-00.mp4",
      "time_slot": "17:00 \u2013 18:00",
      "url": "https://drive.google.com/file/d/16jHEdE33nrAy3ENPESihnHmZHMYV2A9b/view",
      "count_mode": "inbound",
      "line": [
        [
          0.06,
          0.61
        ],
        [
          0.555,
          0.535
        ]
      ],
      "inbound": "down",
      "line_source": "C7 / C18_Lens2 3-Arm O-D Gates (Inbound/Internal)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.06,
              0.61
            ],
            [
              0.555,
              0.535
            ]
          ],
          "label": "Central Rd east (LK054)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.79,
              0.488
            ],
            [
              0.985,
              0.642
            ]
          ],
          "label": "Saunders Pl (LK051)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.125,
              0.905
            ],
            [
              0.98,
              0.765
            ]
          ],
          "label": "Central Rd west (LK033)"
        }
      ]
    },
    {
      "id": "c7_c18_20261217_18_19",
      "dataset": "day1_3",
      "place_code": "C7",
      "place_name": "Central Road / Saunders Place",
      "camera_id": "C18",
      "lens": "Lens2",
      "date": "2026-12-17",
      "name": "C18_Lens2_2026-12-17_18-00_to_19-00.mp4",
      "time_slot": "18:00 \u2013 19:00",
      "url": "https://drive.google.com/file/d/18GY7HlzQ_07duzR8J5u7C58QOFAzYVbJ/view",
      "count_mode": "inbound",
      "line": [
        [
          0.06,
          0.61
        ],
        [
          0.555,
          0.535
        ]
      ],
      "inbound": "down",
      "line_source": "C7 / C18_Lens2 3-Arm O-D Gates (Inbound/Internal)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.06,
              0.61
            ],
            [
              0.555,
              0.535
            ]
          ],
          "label": "Central Rd east (LK054)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.79,
              0.488
            ],
            [
              0.985,
              0.642
            ]
          ],
          "label": "Saunders Pl (LK051)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.125,
              0.905
            ],
            [
              0.98,
              0.765
            ]
          ],
          "label": "Central Rd west (LK033)"
        }
      ]
    },
    {
      "id": "c7_c18_20261217_19_20",
      "dataset": "day1_3",
      "place_code": "C7",
      "place_name": "Central Road / Saunders Place",
      "camera_id": "C18",
      "lens": "Lens2",
      "date": "2026-12-17",
      "name": "C18_Lens2_2026-12-17_19-00_to_20-00.mp4",
      "time_slot": "19:00 \u2013 20:00",
      "url": "https://drive.google.com/file/d/1pKEdinJqq4rbQw844ERj97g-vFBzLi5_/view",
      "count_mode": "inbound",
      "line": [
        [
          0.06,
          0.61
        ],
        [
          0.555,
          0.535
        ]
      ],
      "inbound": "down",
      "line_source": "C7 / C18_Lens2 3-Arm O-D Gates (Inbound/Internal)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.06,
              0.61
            ],
            [
              0.555,
              0.535
            ]
          ],
          "label": "Central Rd east (LK054)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.79,
              0.488
            ],
            [
              0.985,
              0.642
            ]
          ],
          "label": "Saunders Pl (LK051)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.125,
              0.905
            ],
            [
              0.98,
              0.765
            ]
          ],
          "label": "Central Rd west (LK033)"
        }
      ]
    },
    {
      "id": "c9_c36_20261217_07_08",
      "dataset": "day1_3",
      "place_code": "C9",
      "place_name": "Sir Ratnajothi Saravanamuttu Mawatha / St Paul's Mawatha (also S6)",
      "camera_id": "C36",
      "lens": "Lens2",
      "date": "2026-12-17",
      "name": "C36_Lens2_2026-12-17_07-00_to_08-00.mp4",
      "time_slot": "07:00 \u2013 08:00",
      "url": "https://drive.google.com/file/d/14AL1qKgHlaCKp0Vl403cNIDMf6ije70m/view",
      "count_mode": "outbound",
      "line": [
        [
          0.025,
          0.72
        ],
        [
          0.555,
          0.895
        ]
      ],
      "inbound": "up",
      "line_source": "C9 / C36_Lens2 3-Arm O-D Gates (Outbound/Internal)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.195,
              0.315
            ],
            [
              0.735,
              0.355
            ]
          ],
          "label": "Sir Ratnajothi Mw west (LK034)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.755,
              0.375
            ],
            [
              0.655,
              0.685
            ]
          ],
          "label": "St Paul's Mw (LK055)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.025,
              0.72
            ],
            [
              0.555,
              0.895
            ]
          ],
          "label": "Sir Ratnajothi Mw east (LK056)"
        }
      ]
    },
    {
      "id": "c9_c36_20261217_08_09",
      "dataset": "day1_3",
      "place_code": "C9",
      "place_name": "Sir Ratnajothi Saravanamuttu Mawatha / St Paul's Mawatha (also S6)",
      "camera_id": "C36",
      "lens": "Lens2",
      "date": "2026-12-17",
      "name": "C36_Lens2_2026-12-17_08-00_to_09-00.mp4",
      "time_slot": "08:00 \u2013 09:00",
      "url": "https://drive.google.com/file/d/1FA_eilkXVpQdefjxABbq9Tcy-9FJ9wEa/view",
      "count_mode": "outbound",
      "line": [
        [
          0.025,
          0.72
        ],
        [
          0.555,
          0.895
        ]
      ],
      "inbound": "up",
      "line_source": "C9 / C36_Lens2 3-Arm O-D Gates (Outbound/Internal)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.195,
              0.315
            ],
            [
              0.735,
              0.355
            ]
          ],
          "label": "Sir Ratnajothi Mw west (LK034)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.755,
              0.375
            ],
            [
              0.655,
              0.685
            ]
          ],
          "label": "St Paul's Mw (LK055)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.025,
              0.72
            ],
            [
              0.555,
              0.895
            ]
          ],
          "label": "Sir Ratnajothi Mw east (LK056)"
        }
      ]
    },
    {
      "id": "c9_c36_20261217_09_10",
      "dataset": "day1_3",
      "place_code": "C9",
      "place_name": "Sir Ratnajothi Saravanamuttu Mawatha / St Paul's Mawatha (also S6)",
      "camera_id": "C36",
      "lens": "Lens2",
      "date": "2026-12-17",
      "name": "C36_Lens2_2026-12-17_09-00_to_10-00.mp4",
      "time_slot": "09:00 \u2013 10:00",
      "url": "https://drive.google.com/file/d/1vw9b0ho9976YY5oIzASZIOpkIWWSTd03/view",
      "count_mode": "outbound",
      "line": [
        [
          0.025,
          0.72
        ],
        [
          0.555,
          0.895
        ]
      ],
      "inbound": "up",
      "line_source": "C9 / C36_Lens2 3-Arm O-D Gates (Outbound/Internal)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.195,
              0.315
            ],
            [
              0.735,
              0.355
            ]
          ],
          "label": "Sir Ratnajothi Mw west (LK034)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.755,
              0.375
            ],
            [
              0.655,
              0.685
            ]
          ],
          "label": "St Paul's Mw (LK055)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.025,
              0.72
            ],
            [
              0.555,
              0.895
            ]
          ],
          "label": "Sir Ratnajothi Mw east (LK056)"
        }
      ]
    },
    {
      "id": "c9_c36_20261217_10_11",
      "dataset": "day1_3",
      "place_code": "C9",
      "place_name": "Sir Ratnajothi Saravanamuttu Mawatha / St Paul's Mawatha (also S6)",
      "camera_id": "C36",
      "lens": "Lens2",
      "date": "2026-12-17",
      "name": "C36_Lens2_2026-12-17_10-00_to_11-00.mp4",
      "time_slot": "10:00 \u2013 11:00",
      "url": "https://drive.google.com/file/d/1foTBmw6AIEw5HHgfw7U_K7nNWGOn4fJu/view",
      "count_mode": "outbound",
      "line": [
        [
          0.025,
          0.72
        ],
        [
          0.555,
          0.895
        ]
      ],
      "inbound": "up",
      "line_source": "C9 / C36_Lens2 3-Arm O-D Gates (Outbound/Internal)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.195,
              0.315
            ],
            [
              0.735,
              0.355
            ]
          ],
          "label": "Sir Ratnajothi Mw west (LK034)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.755,
              0.375
            ],
            [
              0.655,
              0.685
            ]
          ],
          "label": "St Paul's Mw (LK055)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.025,
              0.72
            ],
            [
              0.555,
              0.895
            ]
          ],
          "label": "Sir Ratnajothi Mw east (LK056)"
        }
      ]
    },
    {
      "id": "c9_c36_20261217_11_12",
      "dataset": "day1_3",
      "place_code": "C9",
      "place_name": "Sir Ratnajothi Saravanamuttu Mawatha / St Paul's Mawatha (also S6)",
      "camera_id": "C36",
      "lens": "Lens2",
      "date": "2026-12-17",
      "name": "C36_Lens2_2026-12-17_11-00_to_12-00.mp4",
      "time_slot": "11:00 \u2013 12:00",
      "url": "https://drive.google.com/file/d/1DQisZ7DQVyIJdFox3TKaiqgnt49W1DNT/view",
      "count_mode": "outbound",
      "line": [
        [
          0.025,
          0.72
        ],
        [
          0.555,
          0.895
        ]
      ],
      "inbound": "up",
      "line_source": "C9 / C36_Lens2 3-Arm O-D Gates (Outbound/Internal)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.195,
              0.315
            ],
            [
              0.735,
              0.355
            ]
          ],
          "label": "Sir Ratnajothi Mw west (LK034)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.755,
              0.375
            ],
            [
              0.655,
              0.685
            ]
          ],
          "label": "St Paul's Mw (LK055)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.025,
              0.72
            ],
            [
              0.555,
              0.895
            ]
          ],
          "label": "Sir Ratnajothi Mw east (LK056)"
        }
      ]
    },
    {
      "id": "c9_c36_20261217_12_13",
      "dataset": "day1_3",
      "place_code": "C9",
      "place_name": "Sir Ratnajothi Saravanamuttu Mawatha / St Paul's Mawatha (also S6)",
      "camera_id": "C36",
      "lens": "Lens2",
      "date": "2026-12-17",
      "name": "C36_Lens2_2026-12-17_12-00_to_13-00.mp4",
      "time_slot": "12:00 \u2013 13:00",
      "url": "https://drive.google.com/file/d/1nZy8Uw1Ll7ptkgyQmSwASKSC29zohYiG/view",
      "count_mode": "outbound",
      "line": [
        [
          0.025,
          0.72
        ],
        [
          0.555,
          0.895
        ]
      ],
      "inbound": "up",
      "line_source": "C9 / C36_Lens2 3-Arm O-D Gates (Outbound/Internal)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.195,
              0.315
            ],
            [
              0.735,
              0.355
            ]
          ],
          "label": "Sir Ratnajothi Mw west (LK034)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.755,
              0.375
            ],
            [
              0.655,
              0.685
            ]
          ],
          "label": "St Paul's Mw (LK055)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.025,
              0.72
            ],
            [
              0.555,
              0.895
            ]
          ],
          "label": "Sir Ratnajothi Mw east (LK056)"
        }
      ]
    },
    {
      "id": "c9_c36_20261217_13_14",
      "dataset": "day1_3",
      "place_code": "C9",
      "place_name": "Sir Ratnajothi Saravanamuttu Mawatha / St Paul's Mawatha (also S6)",
      "camera_id": "C36",
      "lens": "Lens2",
      "date": "2026-12-17",
      "name": "C36_Lens2_2026-12-17_13-00_to_14-00.mp4",
      "time_slot": "13:00 \u2013 14:00",
      "url": "https://drive.google.com/file/d/1Awfr3AIj-QAzX-BJhbPCQ4UKu0BsNGJD/view",
      "count_mode": "outbound",
      "line": [
        [
          0.025,
          0.72
        ],
        [
          0.555,
          0.895
        ]
      ],
      "inbound": "up",
      "line_source": "C9 / C36_Lens2 3-Arm O-D Gates (Outbound/Internal)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.195,
              0.315
            ],
            [
              0.735,
              0.355
            ]
          ],
          "label": "Sir Ratnajothi Mw west (LK034)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.755,
              0.375
            ],
            [
              0.655,
              0.685
            ]
          ],
          "label": "St Paul's Mw (LK055)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.025,
              0.72
            ],
            [
              0.555,
              0.895
            ]
          ],
          "label": "Sir Ratnajothi Mw east (LK056)"
        }
      ]
    },
    {
      "id": "c9_c36_20261217_14_15",
      "dataset": "day1_3",
      "place_code": "C9",
      "place_name": "Sir Ratnajothi Saravanamuttu Mawatha / St Paul's Mawatha (also S6)",
      "camera_id": "C36",
      "lens": "Lens2",
      "date": "2026-12-17",
      "name": "C36_Lens2_2026-12-17_14-00_to_15-00.mp4",
      "time_slot": "14:00 \u2013 15:00",
      "url": "https://drive.google.com/file/d/13Dz24QAo2aiMwCYWnkQOw3YbRJUxSwFt/view",
      "count_mode": "outbound",
      "line": [
        [
          0.025,
          0.72
        ],
        [
          0.555,
          0.895
        ]
      ],
      "inbound": "up",
      "line_source": "C9 / C36_Lens2 3-Arm O-D Gates (Outbound/Internal)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.195,
              0.315
            ],
            [
              0.735,
              0.355
            ]
          ],
          "label": "Sir Ratnajothi Mw west (LK034)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.755,
              0.375
            ],
            [
              0.655,
              0.685
            ]
          ],
          "label": "St Paul's Mw (LK055)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.025,
              0.72
            ],
            [
              0.555,
              0.895
            ]
          ],
          "label": "Sir Ratnajothi Mw east (LK056)"
        }
      ]
    },
    {
      "id": "c9_c36_20261217_15_16",
      "dataset": "day1_3",
      "place_code": "C9",
      "place_name": "Sir Ratnajothi Saravanamuttu Mawatha / St Paul's Mawatha (also S6)",
      "camera_id": "C36",
      "lens": "Lens2",
      "date": "2026-12-17",
      "name": "C36_Lens2_2026-12-17_15-00_to_16-00.mp4",
      "time_slot": "15:00 \u2013 16:00",
      "url": "https://drive.google.com/file/d/1MlMVIRvgdZ5QQUttUtQFy6D7or3cpLt-/view",
      "count_mode": "outbound",
      "line": [
        [
          0.025,
          0.72
        ],
        [
          0.555,
          0.895
        ]
      ],
      "inbound": "up",
      "line_source": "C9 / C36_Lens2 3-Arm O-D Gates (Outbound/Internal)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.195,
              0.315
            ],
            [
              0.735,
              0.355
            ]
          ],
          "label": "Sir Ratnajothi Mw west (LK034)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.755,
              0.375
            ],
            [
              0.655,
              0.685
            ]
          ],
          "label": "St Paul's Mw (LK055)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.025,
              0.72
            ],
            [
              0.555,
              0.895
            ]
          ],
          "label": "Sir Ratnajothi Mw east (LK056)"
        }
      ]
    },
    {
      "id": "c9_c36_20261217_16_17",
      "dataset": "day1_3",
      "place_code": "C9",
      "place_name": "Sir Ratnajothi Saravanamuttu Mawatha / St Paul's Mawatha (also S6)",
      "camera_id": "C36",
      "lens": "Lens2",
      "date": "2026-12-17",
      "name": "C36_Lens2_2026-12-17_16-00_to_17-00.mp4",
      "time_slot": "16:00 \u2013 17:00",
      "url": "https://drive.google.com/file/d/1ByWIJfcL5UoPsCZp4OQOtyp-YD_cQbWZ/view",
      "count_mode": "outbound",
      "line": [
        [
          0.025,
          0.72
        ],
        [
          0.555,
          0.895
        ]
      ],
      "inbound": "up",
      "line_source": "C9 / C36_Lens2 3-Arm O-D Gates (Outbound/Internal)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.195,
              0.315
            ],
            [
              0.735,
              0.355
            ]
          ],
          "label": "Sir Ratnajothi Mw west (LK034)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.755,
              0.375
            ],
            [
              0.655,
              0.685
            ]
          ],
          "label": "St Paul's Mw (LK055)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.025,
              0.72
            ],
            [
              0.555,
              0.895
            ]
          ],
          "label": "Sir Ratnajothi Mw east (LK056)"
        }
      ]
    },
    {
      "id": "c9_c36_20261217_17_18",
      "dataset": "day1_3",
      "place_code": "C9",
      "place_name": "Sir Ratnajothi Saravanamuttu Mawatha / St Paul's Mawatha (also S6)",
      "camera_id": "C36",
      "lens": "Lens2",
      "date": "2026-12-17",
      "name": "C36_Lens2_2026-12-17_17-00_to_18-00.mp4",
      "time_slot": "17:00 \u2013 18:00",
      "url": "https://drive.google.com/file/d/1HQWP5OexydzXqA6ne73tueiaQnjGuRSA/view",
      "count_mode": "outbound",
      "line": [
        [
          0.025,
          0.72
        ],
        [
          0.555,
          0.895
        ]
      ],
      "inbound": "up",
      "line_source": "C9 / C36_Lens2 3-Arm O-D Gates (Outbound/Internal)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.195,
              0.315
            ],
            [
              0.735,
              0.355
            ]
          ],
          "label": "Sir Ratnajothi Mw west (LK034)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.755,
              0.375
            ],
            [
              0.655,
              0.685
            ]
          ],
          "label": "St Paul's Mw (LK055)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.025,
              0.72
            ],
            [
              0.555,
              0.895
            ]
          ],
          "label": "Sir Ratnajothi Mw east (LK056)"
        }
      ]
    },
    {
      "id": "c9_c36_20261217_18_19",
      "dataset": "day1_3",
      "place_code": "C9",
      "place_name": "Sir Ratnajothi Saravanamuttu Mawatha / St Paul's Mawatha (also S6)",
      "camera_id": "C36",
      "lens": "Lens2",
      "date": "2026-12-17",
      "name": "C36_Lens2_2026-12-17_18-00_to_19-00.mp4",
      "time_slot": "18:00 \u2013 19:00",
      "url": "https://drive.google.com/file/d/1lqs_7giOH5RBzC8E-ZT-DpeoEW2gwtlr/view",
      "count_mode": "outbound",
      "line": [
        [
          0.025,
          0.72
        ],
        [
          0.555,
          0.895
        ]
      ],
      "inbound": "up",
      "line_source": "C9 / C36_Lens2 3-Arm O-D Gates (Outbound/Internal)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.195,
              0.315
            ],
            [
              0.735,
              0.355
            ]
          ],
          "label": "Sir Ratnajothi Mw west (LK034)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.755,
              0.375
            ],
            [
              0.655,
              0.685
            ]
          ],
          "label": "St Paul's Mw (LK055)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.025,
              0.72
            ],
            [
              0.555,
              0.895
            ]
          ],
          "label": "Sir Ratnajothi Mw east (LK056)"
        }
      ]
    },
    {
      "id": "c11_c2_20261212_08_09",
      "dataset": "day1_3",
      "place_code": "C11",
      "place_name": "Sea Street / St Paul's Mawatha",
      "camera_id": "C2",
      "lens": "Lens2",
      "date": "2026-12-12",
      "name": "C2_Lens2_2026-12-12_08-00_to_09-00.mp4",
      "time_slot": "08:00 \u2013 09:00",
      "url": "https://drive.google.com/file/d/12j5di6ldgeIM_Qjdq8OEoIGS5n6Uw6OD/view",
      "count_mode": "outbound",
      "line": [
        [
          0.13,
          0.525
        ],
        [
          0.39,
          0.535
        ]
      ],
      "inbound": "down",
      "line_source": "C11 / C2_Lens2 (Dec 12) 3-Arm O-D Gates (Outbound/Internal)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.35,
              0.685
            ],
            [
              0.965,
              0.73
            ]
          ],
          "label": "Approach (Entry)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.13,
              0.525
            ],
            [
              0.39,
              0.535
            ]
          ],
          "label": "York St Exit (Outbound)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.68,
              0.435
            ],
            [
              0.73,
              0.528
            ]
          ],
          "label": "Roundabout Branch (Internal)"
        }
      ]
    },
    {
      "id": "c11_c2_20261212_09_10",
      "dataset": "day1_3",
      "place_code": "C11",
      "place_name": "Sea Street / St Paul's Mawatha",
      "camera_id": "C2",
      "lens": "Lens2",
      "date": "2026-12-12",
      "name": "C2_Lens2_2026-12-12_09-00_to_10-00.mp4",
      "time_slot": "09:00 \u2013 10:00",
      "url": "https://drive.google.com/file/d/1lOhH8WCwQWFM66z84UAYE0siBnsdzUGn/view",
      "count_mode": "outbound",
      "line": [
        [
          0.13,
          0.525
        ],
        [
          0.39,
          0.535
        ]
      ],
      "inbound": "down",
      "line_source": "C11 / C2_Lens2 (Dec 12) 3-Arm O-D Gates (Outbound/Internal)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.35,
              0.685
            ],
            [
              0.965,
              0.73
            ]
          ],
          "label": "Approach (Entry)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.13,
              0.525
            ],
            [
              0.39,
              0.535
            ]
          ],
          "label": "York St Exit (Outbound)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.68,
              0.435
            ],
            [
              0.73,
              0.528
            ]
          ],
          "label": "Roundabout Branch (Internal)"
        }
      ]
    },
    {
      "id": "c11_c2_20261212_10_11",
      "dataset": "day1_3",
      "place_code": "C11",
      "place_name": "Sea Street / St Paul's Mawatha",
      "camera_id": "C2",
      "lens": "Lens2",
      "date": "2026-12-12",
      "name": "C2_Lens2_2026-12-12_10-00_to_11-00.mp4",
      "time_slot": "10:00 \u2013 11:00",
      "url": "https://drive.google.com/file/d/18-UtxC9wUr5JJNQn-QbXWBSgATisuB2s/view",
      "count_mode": "outbound",
      "line": [
        [
          0.13,
          0.525
        ],
        [
          0.39,
          0.535
        ]
      ],
      "inbound": "down",
      "line_source": "C11 / C2_Lens2 (Dec 12) 3-Arm O-D Gates (Outbound/Internal)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.35,
              0.685
            ],
            [
              0.965,
              0.73
            ]
          ],
          "label": "Approach (Entry)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.13,
              0.525
            ],
            [
              0.39,
              0.535
            ]
          ],
          "label": "York St Exit (Outbound)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.68,
              0.435
            ],
            [
              0.73,
              0.528
            ]
          ],
          "label": "Roundabout Branch (Internal)"
        }
      ]
    },
    {
      "id": "c11_c2_20261212_11_12",
      "dataset": "day1_3",
      "place_code": "C11",
      "place_name": "Sea Street / St Paul's Mawatha",
      "camera_id": "C2",
      "lens": "Lens2",
      "date": "2026-12-12",
      "name": "C2_Lens2_2026-12-12_11-00_to_12-00.mp4",
      "time_slot": "11:00 \u2013 12:00",
      "url": "https://drive.google.com/file/d/1TRh3GbHsgDtpn_b05nEONq8Pvp3KRLoR/view",
      "count_mode": "outbound",
      "line": [
        [
          0.13,
          0.525
        ],
        [
          0.39,
          0.535
        ]
      ],
      "inbound": "down",
      "line_source": "C11 / C2_Lens2 (Dec 12) 3-Arm O-D Gates (Outbound/Internal)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.35,
              0.685
            ],
            [
              0.965,
              0.73
            ]
          ],
          "label": "Approach (Entry)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.13,
              0.525
            ],
            [
              0.39,
              0.535
            ]
          ],
          "label": "York St Exit (Outbound)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.68,
              0.435
            ],
            [
              0.73,
              0.528
            ]
          ],
          "label": "Roundabout Branch (Internal)"
        }
      ]
    },
    {
      "id": "c11_c2_20261212_12_13",
      "dataset": "day1_3",
      "place_code": "C11",
      "place_name": "Sea Street / St Paul's Mawatha",
      "camera_id": "C2",
      "lens": "Lens2",
      "date": "2026-12-12",
      "name": "C2_Lens2_2026-12-12_12-00_to_13-00.mp4",
      "time_slot": "12:00 \u2013 13:00",
      "url": "https://drive.google.com/file/d/1ng1w4FKD-h1wJFSXPyVXhsBaOGJPcvUA/view",
      "count_mode": "outbound",
      "line": [
        [
          0.13,
          0.525
        ],
        [
          0.39,
          0.535
        ]
      ],
      "inbound": "down",
      "line_source": "C11 / C2_Lens2 (Dec 12) 3-Arm O-D Gates (Outbound/Internal)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.35,
              0.685
            ],
            [
              0.965,
              0.73
            ]
          ],
          "label": "Approach (Entry)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.13,
              0.525
            ],
            [
              0.39,
              0.535
            ]
          ],
          "label": "York St Exit (Outbound)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.68,
              0.435
            ],
            [
              0.73,
              0.528
            ]
          ],
          "label": "Roundabout Branch (Internal)"
        }
      ]
    },
    {
      "id": "c11_c2_20261212_13_14",
      "dataset": "day1_3",
      "place_code": "C11",
      "place_name": "Sea Street / St Paul's Mawatha",
      "camera_id": "C2",
      "lens": "Lens2",
      "date": "2026-12-12",
      "name": "C2_Lens2_2026-12-12_13-00_to_14-00.mp4",
      "time_slot": "13:00 \u2013 14:00",
      "url": "https://drive.google.com/file/d/1vTjXiOG28m4NsA5Z9qpIY8tgbTG31CHi/view",
      "count_mode": "outbound",
      "line": [
        [
          0.13,
          0.525
        ],
        [
          0.39,
          0.535
        ]
      ],
      "inbound": "down",
      "line_source": "C11 / C2_Lens2 (Dec 12) 3-Arm O-D Gates (Outbound/Internal)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.35,
              0.685
            ],
            [
              0.965,
              0.73
            ]
          ],
          "label": "Approach (Entry)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.13,
              0.525
            ],
            [
              0.39,
              0.535
            ]
          ],
          "label": "York St Exit (Outbound)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.68,
              0.435
            ],
            [
              0.73,
              0.528
            ]
          ],
          "label": "Roundabout Branch (Internal)"
        }
      ]
    },
    {
      "id": "c11_c2_20261212_14_15",
      "dataset": "day1_3",
      "place_code": "C11",
      "place_name": "Sea Street / St Paul's Mawatha",
      "camera_id": "C2",
      "lens": "Lens2",
      "date": "2026-12-12",
      "name": "C2_Lens2_2026-12-12_14-00_to_15-00.mp4",
      "time_slot": "14:00 \u2013 15:00",
      "url": "https://drive.google.com/file/d/1nRUZZ74PQuKeCxrFmNm6K443BPkLhKP4/view",
      "count_mode": "outbound",
      "line": [
        [
          0.13,
          0.525
        ],
        [
          0.39,
          0.535
        ]
      ],
      "inbound": "down",
      "line_source": "C11 / C2_Lens2 (Dec 12) 3-Arm O-D Gates (Outbound/Internal)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.35,
              0.685
            ],
            [
              0.965,
              0.73
            ]
          ],
          "label": "Approach (Entry)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.13,
              0.525
            ],
            [
              0.39,
              0.535
            ]
          ],
          "label": "York St Exit (Outbound)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.68,
              0.435
            ],
            [
              0.73,
              0.528
            ]
          ],
          "label": "Roundabout Branch (Internal)"
        }
      ]
    },
    {
      "id": "c11_c2_20261212_15_16",
      "dataset": "day1_3",
      "place_code": "C11",
      "place_name": "Sea Street / St Paul's Mawatha",
      "camera_id": "C2",
      "lens": "Lens2",
      "date": "2026-12-12",
      "name": "C2_Lens2_2026-12-12_15-00_to_16-00.mp4",
      "time_slot": "15:00 \u2013 16:00",
      "url": "https://drive.google.com/file/d/1U9ci0Hv9aeEeuRjip5ngET77kDd8fu3P/view",
      "count_mode": "outbound",
      "line": [
        [
          0.13,
          0.525
        ],
        [
          0.39,
          0.535
        ]
      ],
      "inbound": "down",
      "line_source": "C11 / C2_Lens2 (Dec 12) 3-Arm O-D Gates (Outbound/Internal)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.35,
              0.685
            ],
            [
              0.965,
              0.73
            ]
          ],
          "label": "Approach (Entry)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.13,
              0.525
            ],
            [
              0.39,
              0.535
            ]
          ],
          "label": "York St Exit (Outbound)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.68,
              0.435
            ],
            [
              0.73,
              0.528
            ]
          ],
          "label": "Roundabout Branch (Internal)"
        }
      ]
    },
    {
      "id": "c11_c2_20261212_16_17",
      "dataset": "day1_3",
      "place_code": "C11",
      "place_name": "Sea Street / St Paul's Mawatha",
      "camera_id": "C2",
      "lens": "Lens2",
      "date": "2026-12-12",
      "name": "C2_Lens2_2026-12-12_16-00_to_17-00.mp4",
      "time_slot": "16:00 \u2013 17:00",
      "url": "https://drive.google.com/file/d/1Fi1-bXjh-2lXlTbaF1d0qC36kN23nVMb/view",
      "count_mode": "outbound",
      "line": [
        [
          0.13,
          0.525
        ],
        [
          0.39,
          0.535
        ]
      ],
      "inbound": "down",
      "line_source": "C11 / C2_Lens2 (Dec 12) 3-Arm O-D Gates (Outbound/Internal)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.35,
              0.685
            ],
            [
              0.965,
              0.73
            ]
          ],
          "label": "Approach (Entry)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.13,
              0.525
            ],
            [
              0.39,
              0.535
            ]
          ],
          "label": "York St Exit (Outbound)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.68,
              0.435
            ],
            [
              0.73,
              0.528
            ]
          ],
          "label": "Roundabout Branch (Internal)"
        }
      ]
    },
    {
      "id": "c11_c2_20261212_17_18",
      "dataset": "day1_3",
      "place_code": "C11",
      "place_name": "Sea Street / St Paul's Mawatha",
      "camera_id": "C2",
      "lens": "Lens2",
      "date": "2026-12-12",
      "name": "C2_Lens2_2026-12-12_17-00_to_18-00.mp4",
      "time_slot": "17:00 \u2013 18:00",
      "url": "https://drive.google.com/file/d/1ZkP5ai-bjwkXbSzQXwq9xoTbyGeS8rai/view",
      "count_mode": "outbound",
      "line": [
        [
          0.13,
          0.525
        ],
        [
          0.39,
          0.535
        ]
      ],
      "inbound": "down",
      "line_source": "C11 / C2_Lens2 (Dec 12) 3-Arm O-D Gates (Outbound/Internal)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.35,
              0.685
            ],
            [
              0.965,
              0.73
            ]
          ],
          "label": "Approach (Entry)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.13,
              0.525
            ],
            [
              0.39,
              0.535
            ]
          ],
          "label": "York St Exit (Outbound)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.68,
              0.435
            ],
            [
              0.73,
              0.528
            ]
          ],
          "label": "Roundabout Branch (Internal)"
        }
      ]
    },
    {
      "id": "c11_c2_20261212_18_19",
      "dataset": "day1_3",
      "place_code": "C11",
      "place_name": "Sea Street / St Paul's Mawatha",
      "camera_id": "C2",
      "lens": "Lens2",
      "date": "2026-12-12",
      "name": "C2_Lens2_2026-12-12_18-00_to_19-00.mp4",
      "time_slot": "18:00 \u2013 19:00",
      "url": "https://drive.google.com/file/d/11mwLKtf78u4BleEqxgFhKWeWxFDkwxfh/view",
      "count_mode": "outbound",
      "line": [
        [
          0.13,
          0.525
        ],
        [
          0.39,
          0.535
        ]
      ],
      "inbound": "down",
      "line_source": "C11 / C2_Lens2 (Dec 12) 3-Arm O-D Gates (Outbound/Internal)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.35,
              0.685
            ],
            [
              0.965,
              0.73
            ]
          ],
          "label": "Approach (Entry)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.13,
              0.525
            ],
            [
              0.39,
              0.535
            ]
          ],
          "label": "York St Exit (Outbound)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.68,
              0.435
            ],
            [
              0.73,
              0.528
            ]
          ],
          "label": "Roundabout Branch (Internal)"
        }
      ]
    },
    {
      "id": "c11_c2_20261212_19_20",
      "dataset": "day1_3",
      "place_code": "C11",
      "place_name": "Sea Street / St Paul's Mawatha",
      "camera_id": "C2",
      "lens": "Lens2",
      "date": "2026-12-12",
      "name": "C2_Lens2_2026-12-12_19-00_to_20-00.mp4",
      "time_slot": "19:00 \u2013 20:00",
      "url": "https://drive.google.com/file/d/16vBozRTvqe2roQScexKTscZzFh6WpDXS/view",
      "count_mode": "outbound",
      "line": [
        [
          0.13,
          0.525
        ],
        [
          0.39,
          0.535
        ]
      ],
      "inbound": "down",
      "line_source": "C11 / C2_Lens2 (Dec 12) 3-Arm O-D Gates (Outbound/Internal)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.35,
              0.685
            ],
            [
              0.965,
              0.73
            ]
          ],
          "label": "Approach (Entry)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.13,
              0.525
            ],
            [
              0.39,
              0.535
            ]
          ],
          "label": "York St Exit (Outbound)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.68,
              0.435
            ],
            [
              0.73,
              0.528
            ]
          ],
          "label": "Roundabout Branch (Internal)"
        }
      ]
    },
    {
      "id": "c11_c2_20261217_07_08",
      "dataset": "day1_3",
      "place_code": "C11",
      "place_name": "Sea Street / St Paul's Mawatha",
      "camera_id": "C2",
      "lens": "Lens2",
      "date": "2026-12-17",
      "name": "C2_Lens2_2026-12-17_07-00_to_08-00.mp4",
      "time_slot": "07:00 \u2013 08:00",
      "url": "https://drive.google.com/file/d/1l3Cu3shy6kvORf62TNCORfowh82wipn4/view",
      "count_mode": "outbound",
      "line": [
        [
          0.12,
          0.712
        ],
        [
          0.195,
          0.998
        ]
      ],
      "inbound": "right",
      "line_source": "C11 / C2_Lens2 3-Arm O-D Gates (Outbound/Internal)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.68,
              0.675
            ],
            [
              0.745,
              0.998
            ]
          ],
          "label": "Sea St south (LK066)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.12,
              0.712
            ],
            [
              0.195,
              0.998
            ]
          ],
          "label": "Sea St north (LK069)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.255,
              0.575
            ],
            [
              0.62,
              0.585
            ]
          ],
          "label": "St Paul's Mw (LK067)"
        }
      ]
    },
    {
      "id": "c11_c2_20261217_08_09",
      "dataset": "day1_3",
      "place_code": "C11",
      "place_name": "Sea Street / St Paul's Mawatha",
      "camera_id": "C2",
      "lens": "Lens2",
      "date": "2026-12-17",
      "name": "C2_Lens2_2026-12-17_08-00_to_09-00.mp4",
      "time_slot": "08:00 \u2013 09:00",
      "url": "https://drive.google.com/file/d/1bQj8QY82xxh_hpSxjxS2PhivfcPHHIid/view",
      "count_mode": "outbound",
      "line": [
        [
          0.12,
          0.712
        ],
        [
          0.195,
          0.998
        ]
      ],
      "inbound": "right",
      "line_source": "C11 / C2_Lens2 3-Arm O-D Gates (Outbound/Internal)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.68,
              0.675
            ],
            [
              0.745,
              0.998
            ]
          ],
          "label": "Sea St south (LK066)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.12,
              0.712
            ],
            [
              0.195,
              0.998
            ]
          ],
          "label": "Sea St north (LK069)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.255,
              0.575
            ],
            [
              0.62,
              0.585
            ]
          ],
          "label": "St Paul's Mw (LK067)"
        }
      ]
    },
    {
      "id": "c11_c2_20261217_09_10",
      "dataset": "day1_3",
      "place_code": "C11",
      "place_name": "Sea Street / St Paul's Mawatha",
      "camera_id": "C2",
      "lens": "Lens2",
      "date": "2026-12-17",
      "name": "C2_Lens2_2026-12-17_09-00_to_10-00.mp4",
      "time_slot": "09:00 \u2013 10:00",
      "url": "https://drive.google.com/file/d/1TRX_YmGDgHGK_ugzp5SrIa7LECy53D5b/view",
      "count_mode": "outbound",
      "line": [
        [
          0.12,
          0.712
        ],
        [
          0.195,
          0.998
        ]
      ],
      "inbound": "right",
      "line_source": "C11 / C2_Lens2 3-Arm O-D Gates (Outbound/Internal)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.68,
              0.675
            ],
            [
              0.745,
              0.998
            ]
          ],
          "label": "Sea St south (LK066)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.12,
              0.712
            ],
            [
              0.195,
              0.998
            ]
          ],
          "label": "Sea St north (LK069)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.255,
              0.575
            ],
            [
              0.62,
              0.585
            ]
          ],
          "label": "St Paul's Mw (LK067)"
        }
      ]
    },
    {
      "id": "c11_c2_20261217_10_11",
      "dataset": "day1_3",
      "place_code": "C11",
      "place_name": "Sea Street / St Paul's Mawatha",
      "camera_id": "C2",
      "lens": "Lens2",
      "date": "2026-12-17",
      "name": "C2_Lens2_2026-12-17_10-00_to_11-00.mp4",
      "time_slot": "10:00 \u2013 11:00",
      "url": "https://drive.google.com/file/d/1bcuVw-l8g50mS1tDUTNr_MvSfaLcxcXy/view",
      "count_mode": "outbound",
      "line": [
        [
          0.12,
          0.712
        ],
        [
          0.195,
          0.998
        ]
      ],
      "inbound": "right",
      "line_source": "C11 / C2_Lens2 3-Arm O-D Gates (Outbound/Internal)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.68,
              0.675
            ],
            [
              0.745,
              0.998
            ]
          ],
          "label": "Sea St south (LK066)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.12,
              0.712
            ],
            [
              0.195,
              0.998
            ]
          ],
          "label": "Sea St north (LK069)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.255,
              0.575
            ],
            [
              0.62,
              0.585
            ]
          ],
          "label": "St Paul's Mw (LK067)"
        }
      ]
    },
    {
      "id": "c11_c2_20261217_11_12",
      "dataset": "day1_3",
      "place_code": "C11",
      "place_name": "Sea Street / St Paul's Mawatha",
      "camera_id": "C2",
      "lens": "Lens2",
      "date": "2026-12-17",
      "name": "C2_Lens2_2026-12-17_11-00_to_12-00.mp4",
      "time_slot": "11:00 \u2013 12:00",
      "url": "https://drive.google.com/file/d/19zrxiBWW-DsRJuMxBrQmnb5UtoEHHh1w/view",
      "count_mode": "outbound",
      "line": [
        [
          0.12,
          0.712
        ],
        [
          0.195,
          0.998
        ]
      ],
      "inbound": "right",
      "line_source": "C11 / C2_Lens2 3-Arm O-D Gates (Outbound/Internal)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.68,
              0.675
            ],
            [
              0.745,
              0.998
            ]
          ],
          "label": "Sea St south (LK066)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.12,
              0.712
            ],
            [
              0.195,
              0.998
            ]
          ],
          "label": "Sea St north (LK069)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.255,
              0.575
            ],
            [
              0.62,
              0.585
            ]
          ],
          "label": "St Paul's Mw (LK067)"
        }
      ]
    },
    {
      "id": "c11_c2_20261217_12_13",
      "dataset": "day1_3",
      "place_code": "C11",
      "place_name": "Sea Street / St Paul's Mawatha",
      "camera_id": "C2",
      "lens": "Lens2",
      "date": "2026-12-17",
      "name": "C2_Lens2_2026-12-17_12-00_to_13-00.mp4",
      "time_slot": "12:00 \u2013 13:00",
      "url": "https://drive.google.com/file/d/1ywYdi0N4w2MFfed_X-EbjktI8LvRzB6R/view",
      "count_mode": "outbound",
      "line": [
        [
          0.12,
          0.712
        ],
        [
          0.195,
          0.998
        ]
      ],
      "inbound": "right",
      "line_source": "C11 / C2_Lens2 3-Arm O-D Gates (Outbound/Internal)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.68,
              0.675
            ],
            [
              0.745,
              0.998
            ]
          ],
          "label": "Sea St south (LK066)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.12,
              0.712
            ],
            [
              0.195,
              0.998
            ]
          ],
          "label": "Sea St north (LK069)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.255,
              0.575
            ],
            [
              0.62,
              0.585
            ]
          ],
          "label": "St Paul's Mw (LK067)"
        }
      ]
    },
    {
      "id": "c11_c2_20261217_13_14",
      "dataset": "day1_3",
      "place_code": "C11",
      "place_name": "Sea Street / St Paul's Mawatha",
      "camera_id": "C2",
      "lens": "Lens2",
      "date": "2026-12-17",
      "name": "C2_Lens2_2026-12-17_13-00_to_14-00.mp4",
      "time_slot": "13:00 \u2013 14:00",
      "url": "https://drive.google.com/file/d/1ogJuxK9IZWF5P15C_F2mvlAavf_AUPRw/view",
      "count_mode": "outbound",
      "line": [
        [
          0.12,
          0.712
        ],
        [
          0.195,
          0.998
        ]
      ],
      "inbound": "right",
      "line_source": "C11 / C2_Lens2 3-Arm O-D Gates (Outbound/Internal)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.68,
              0.675
            ],
            [
              0.745,
              0.998
            ]
          ],
          "label": "Sea St south (LK066)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.12,
              0.712
            ],
            [
              0.195,
              0.998
            ]
          ],
          "label": "Sea St north (LK069)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.255,
              0.575
            ],
            [
              0.62,
              0.585
            ]
          ],
          "label": "St Paul's Mw (LK067)"
        }
      ]
    },
    {
      "id": "c11_c2_20261217_14_15",
      "dataset": "day1_3",
      "place_code": "C11",
      "place_name": "Sea Street / St Paul's Mawatha",
      "camera_id": "C2",
      "lens": "Lens2",
      "date": "2026-12-17",
      "name": "C2_Lens2_2026-12-17_14-00_to_15-00.mp4",
      "time_slot": "14:00 \u2013 15:00",
      "url": "https://drive.google.com/file/d/1vGtcoxko4J5BOQkwuJGegt-PygK2X7OY/view",
      "count_mode": "outbound",
      "line": [
        [
          0.12,
          0.712
        ],
        [
          0.195,
          0.998
        ]
      ],
      "inbound": "right",
      "line_source": "C11 / C2_Lens2 3-Arm O-D Gates (Outbound/Internal)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.68,
              0.675
            ],
            [
              0.745,
              0.998
            ]
          ],
          "label": "Sea St south (LK066)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.12,
              0.712
            ],
            [
              0.195,
              0.998
            ]
          ],
          "label": "Sea St north (LK069)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.255,
              0.575
            ],
            [
              0.62,
              0.585
            ]
          ],
          "label": "St Paul's Mw (LK067)"
        }
      ]
    },
    {
      "id": "c11_c2_20261217_15_16",
      "dataset": "day1_3",
      "place_code": "C11",
      "place_name": "Sea Street / St Paul's Mawatha",
      "camera_id": "C2",
      "lens": "Lens2",
      "date": "2026-12-17",
      "name": "C2_Lens2_2026-12-17_15-00_to_16-00.mp4",
      "time_slot": "15:00 \u2013 16:00",
      "url": "https://drive.google.com/file/d/1aPw7vmSJQ_67sGk2GmbQ6FLgtFhj8qIB/view",
      "count_mode": "outbound",
      "line": [
        [
          0.12,
          0.712
        ],
        [
          0.195,
          0.998
        ]
      ],
      "inbound": "right",
      "line_source": "C11 / C2_Lens2 3-Arm O-D Gates (Outbound/Internal)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.68,
              0.675
            ],
            [
              0.745,
              0.998
            ]
          ],
          "label": "Sea St south (LK066)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.12,
              0.712
            ],
            [
              0.195,
              0.998
            ]
          ],
          "label": "Sea St north (LK069)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.255,
              0.575
            ],
            [
              0.62,
              0.585
            ]
          ],
          "label": "St Paul's Mw (LK067)"
        }
      ]
    },
    {
      "id": "c11_c2_20261217_16_17",
      "dataset": "day1_3",
      "place_code": "C11",
      "place_name": "Sea Street / St Paul's Mawatha",
      "camera_id": "C2",
      "lens": "Lens2",
      "date": "2026-12-17",
      "name": "C2_Lens2_2026-12-17_16-00_to_17-00.mp4",
      "time_slot": "16:00 \u2013 17:00",
      "url": "https://drive.google.com/file/d/1GD49KbWulLeqAW-brxy7g8RDwWu32lKR/view",
      "count_mode": "outbound",
      "line": [
        [
          0.12,
          0.712
        ],
        [
          0.195,
          0.998
        ]
      ],
      "inbound": "right",
      "line_source": "C11 / C2_Lens2 3-Arm O-D Gates (Outbound/Internal)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.68,
              0.675
            ],
            [
              0.745,
              0.998
            ]
          ],
          "label": "Sea St south (LK066)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.12,
              0.712
            ],
            [
              0.195,
              0.998
            ]
          ],
          "label": "Sea St north (LK069)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.255,
              0.575
            ],
            [
              0.62,
              0.585
            ]
          ],
          "label": "St Paul's Mw (LK067)"
        }
      ]
    },
    {
      "id": "c11_c2_20261217_17_18",
      "dataset": "day1_3",
      "place_code": "C11",
      "place_name": "Sea Street / St Paul's Mawatha",
      "camera_id": "C2",
      "lens": "Lens2",
      "date": "2026-12-17",
      "name": "C2_Lens2_2026-12-17_17-00_to_18-00.mp4",
      "time_slot": "17:00 \u2013 18:00",
      "url": "https://drive.google.com/file/d/1Ro2v9e6I30v6KGeWmB7m6Sdn_2d0Qy3m/view",
      "count_mode": "outbound",
      "line": [
        [
          0.12,
          0.712
        ],
        [
          0.195,
          0.998
        ]
      ],
      "inbound": "right",
      "line_source": "C11 / C2_Lens2 3-Arm O-D Gates (Outbound/Internal)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.68,
              0.675
            ],
            [
              0.745,
              0.998
            ]
          ],
          "label": "Sea St south (LK066)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.12,
              0.712
            ],
            [
              0.195,
              0.998
            ]
          ],
          "label": "Sea St north (LK069)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.255,
              0.575
            ],
            [
              0.62,
              0.585
            ]
          ],
          "label": "St Paul's Mw (LK067)"
        }
      ]
    },
    {
      "id": "c11_c2_20261217_18_19",
      "dataset": "day1_3",
      "place_code": "C11",
      "place_name": "Sea Street / St Paul's Mawatha",
      "camera_id": "C2",
      "lens": "Lens2",
      "date": "2026-12-17",
      "name": "C2_Lens2_2026-12-17_18-00_to_19-00.mp4",
      "time_slot": "18:00 \u2013 19:00",
      "url": "https://drive.google.com/file/d/1SN9bUd2IIfr-ViKBgb4jzx4wERVNxVD_/view",
      "count_mode": "outbound",
      "line": [
        [
          0.12,
          0.712
        ],
        [
          0.195,
          0.998
        ]
      ],
      "inbound": "right",
      "line_source": "C11 / C2_Lens2 3-Arm O-D Gates (Outbound/Internal)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.68,
              0.675
            ],
            [
              0.745,
              0.998
            ]
          ],
          "label": "Sea St south (LK066)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.12,
              0.712
            ],
            [
              0.195,
              0.998
            ]
          ],
          "label": "Sea St north (LK069)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.255,
              0.575
            ],
            [
              0.62,
              0.585
            ]
          ],
          "label": "St Paul's Mw (LK067)"
        }
      ]
    },
    {
      "id": "c11_c2_20261217_19_20",
      "dataset": "day1_3",
      "place_code": "C11",
      "place_name": "Sea Street / St Paul's Mawatha",
      "camera_id": "C2",
      "lens": "Lens2",
      "date": "2026-12-17",
      "name": "C2_Lens2_2026-12-17_19-00_to_20-00.mp4",
      "time_slot": "19:00 \u2013 20:00",
      "url": "https://drive.google.com/file/d/1TxphLQUWrLkqQ-Dr5oHaSU3bXgzXW7-i/view",
      "count_mode": "outbound",
      "line": [
        [
          0.12,
          0.712
        ],
        [
          0.195,
          0.998
        ]
      ],
      "inbound": "right",
      "line_source": "C11 / C2_Lens2 3-Arm O-D Gates (Outbound/Internal)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.68,
              0.675
            ],
            [
              0.745,
              0.998
            ]
          ],
          "label": "Sea St south (LK066)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.12,
              0.712
            ],
            [
              0.195,
              0.998
            ]
          ],
          "label": "Sea St north (LK069)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.255,
              0.575
            ],
            [
              0.62,
              0.585
            ]
          ],
          "label": "St Paul's Mw (LK067)"
        }
      ]
    },
    {
      "id": "day4_c12_lens1_20261219_07_08",
      "dataset": "day4",
      "gpu_shard": "day4_a40",
      "place_code": "C5",
      "place_name": "Old Moor Street / Dam Street",
      "camera_id": "C12",
      "lens": "Lens1",
      "date": "2026-12-19",
      "name": "C12_Lens1_2026-12-19_07-00_to_08-00.mp4",
      "time_slot": "07:00 \u2013 08:00",
      "url": "https://drive.google.com/file/d/1lPEG2G_M9LEQSwhTcvPPsjZjEeUt28YA/view",
      "count_mode": "both",
      "line": [
        [
          0.068,
          0.456
        ],
        [
          0.535,
          0.428
        ]
      ],
      "inbound": "down",
      "line_source": "C5 / C12_Lens1 5-Arm O-D Gates (Inbound/Outbound/Internal/External)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.988,
              0.76
            ],
            [
              0.955,
              0.932
            ],
            [
              0.655,
              0.935
            ]
          ],
          "label": "Dam St west (LK050)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.024,
              0.692
            ],
            [
              0.055,
              0.93
            ],
            [
              0.63,
              0.935
            ]
          ],
          "label": "Saunders Pl north (LK047)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.062,
              0.465
            ],
            [
              0.022,
              0.675
            ]
          ],
          "label": "Old Moor St (LK048)"
        },
        {
          "arm": "D",
          "line": [
            [
              0.068,
              0.456
            ],
            [
              0.535,
              0.428
            ]
          ],
          "label": "Dam St east (LK049)"
        },
        {
          "arm": "E",
          "line": [
            [
              0.565,
              0.422
            ],
            [
              0.994,
              0.744
            ]
          ],
          "label": "Saunders Pl south (LK046)"
        }
      ]
    },
    {
      "id": "day4_c12_lens1_20261219_08_09",
      "dataset": "day4",
      "gpu_shard": "day4_a40",
      "place_code": "C5",
      "place_name": "Old Moor Street / Dam Street",
      "camera_id": "C12",
      "lens": "Lens1",
      "date": "2026-12-19",
      "name": "C12_Lens1_2026-12-19_08-00_to_09-00.mp4",
      "time_slot": "08:00 \u2013 09:00",
      "url": "https://drive.google.com/file/d/1aCzzhhWfI29Bs8e_uuLnjWSsv1zzNl3p/view",
      "count_mode": "both",
      "line": [
        [
          0.068,
          0.456
        ],
        [
          0.535,
          0.428
        ]
      ],
      "inbound": "down",
      "line_source": "C5 / C12_Lens1 5-Arm O-D Gates (Inbound/Outbound/Internal/External)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.988,
              0.76
            ],
            [
              0.955,
              0.932
            ],
            [
              0.655,
              0.935
            ]
          ],
          "label": "Dam St west (LK050)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.024,
              0.692
            ],
            [
              0.055,
              0.93
            ],
            [
              0.63,
              0.935
            ]
          ],
          "label": "Saunders Pl north (LK047)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.062,
              0.465
            ],
            [
              0.022,
              0.675
            ]
          ],
          "label": "Old Moor St (LK048)"
        },
        {
          "arm": "D",
          "line": [
            [
              0.068,
              0.456
            ],
            [
              0.535,
              0.428
            ]
          ],
          "label": "Dam St east (LK049)"
        },
        {
          "arm": "E",
          "line": [
            [
              0.565,
              0.422
            ],
            [
              0.994,
              0.744
            ]
          ],
          "label": "Saunders Pl south (LK046)"
        }
      ]
    },
    {
      "id": "day4_c12_lens1_20261219_09_10",
      "dataset": "day4",
      "gpu_shard": "day4_a40",
      "place_code": "C5",
      "place_name": "Old Moor Street / Dam Street",
      "camera_id": "C12",
      "lens": "Lens1",
      "date": "2026-12-19",
      "name": "C12_Lens1_2026-12-19_09-00_to_10-00.mp4",
      "time_slot": "09:00 \u2013 10:00",
      "url": "https://drive.google.com/file/d/1RbDCFK7vc4iN5nNQyWCGQr5bj73lIE1Q/view",
      "count_mode": "both",
      "line": [
        [
          0.068,
          0.456
        ],
        [
          0.535,
          0.428
        ]
      ],
      "inbound": "down",
      "line_source": "C5 / C12_Lens1 5-Arm O-D Gates (Inbound/Outbound/Internal/External)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.988,
              0.76
            ],
            [
              0.955,
              0.932
            ],
            [
              0.655,
              0.935
            ]
          ],
          "label": "Dam St west (LK050)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.024,
              0.692
            ],
            [
              0.055,
              0.93
            ],
            [
              0.63,
              0.935
            ]
          ],
          "label": "Saunders Pl north (LK047)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.062,
              0.465
            ],
            [
              0.022,
              0.675
            ]
          ],
          "label": "Old Moor St (LK048)"
        },
        {
          "arm": "D",
          "line": [
            [
              0.068,
              0.456
            ],
            [
              0.535,
              0.428
            ]
          ],
          "label": "Dam St east (LK049)"
        },
        {
          "arm": "E",
          "line": [
            [
              0.565,
              0.422
            ],
            [
              0.994,
              0.744
            ]
          ],
          "label": "Saunders Pl south (LK046)"
        }
      ]
    },
    {
      "id": "day4_c12_lens1_20261219_10_11",
      "dataset": "day4",
      "gpu_shard": "day4_a40",
      "place_code": "C5",
      "place_name": "Old Moor Street / Dam Street",
      "camera_id": "C12",
      "lens": "Lens1",
      "date": "2026-12-19",
      "name": "C12_Lens1_2026-12-19_10-00_to_11-00.mp4",
      "time_slot": "10:00 \u2013 11:00",
      "url": "https://drive.google.com/file/d/17sO56CneO-X8pTbberFMjfyXjWZruRWi/view",
      "count_mode": "both",
      "line": [
        [
          0.068,
          0.456
        ],
        [
          0.535,
          0.428
        ]
      ],
      "inbound": "down",
      "line_source": "C5 / C12_Lens1 5-Arm O-D Gates (Inbound/Outbound/Internal/External)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.988,
              0.76
            ],
            [
              0.955,
              0.932
            ],
            [
              0.655,
              0.935
            ]
          ],
          "label": "Dam St west (LK050)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.024,
              0.692
            ],
            [
              0.055,
              0.93
            ],
            [
              0.63,
              0.935
            ]
          ],
          "label": "Saunders Pl north (LK047)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.062,
              0.465
            ],
            [
              0.022,
              0.675
            ]
          ],
          "label": "Old Moor St (LK048)"
        },
        {
          "arm": "D",
          "line": [
            [
              0.068,
              0.456
            ],
            [
              0.535,
              0.428
            ]
          ],
          "label": "Dam St east (LK049)"
        },
        {
          "arm": "E",
          "line": [
            [
              0.565,
              0.422
            ],
            [
              0.994,
              0.744
            ]
          ],
          "label": "Saunders Pl south (LK046)"
        }
      ]
    },
    {
      "id": "day4_c12_lens1_20261219_11_12",
      "dataset": "day4",
      "gpu_shard": "day4_a40",
      "place_code": "C5",
      "place_name": "Old Moor Street / Dam Street",
      "camera_id": "C12",
      "lens": "Lens1",
      "date": "2026-12-19",
      "name": "C12_Lens1_2026-12-19_11-00_to_12-00.mp4",
      "time_slot": "11:00 \u2013 12:00",
      "url": "https://drive.google.com/file/d/1aBLa3PXuQMEAceuoExHFmnApdpIAVL2P/view",
      "count_mode": "both",
      "line": [
        [
          0.068,
          0.456
        ],
        [
          0.535,
          0.428
        ]
      ],
      "inbound": "down",
      "line_source": "C5 / C12_Lens1 5-Arm O-D Gates (Inbound/Outbound/Internal/External)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.988,
              0.76
            ],
            [
              0.955,
              0.932
            ],
            [
              0.655,
              0.935
            ]
          ],
          "label": "Dam St west (LK050)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.024,
              0.692
            ],
            [
              0.055,
              0.93
            ],
            [
              0.63,
              0.935
            ]
          ],
          "label": "Saunders Pl north (LK047)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.062,
              0.465
            ],
            [
              0.022,
              0.675
            ]
          ],
          "label": "Old Moor St (LK048)"
        },
        {
          "arm": "D",
          "line": [
            [
              0.068,
              0.456
            ],
            [
              0.535,
              0.428
            ]
          ],
          "label": "Dam St east (LK049)"
        },
        {
          "arm": "E",
          "line": [
            [
              0.565,
              0.422
            ],
            [
              0.994,
              0.744
            ]
          ],
          "label": "Saunders Pl south (LK046)"
        }
      ]
    },
    {
      "id": "day4_c12_lens1_20261219_12_13",
      "dataset": "day4",
      "gpu_shard": "day4_a40",
      "place_code": "C5",
      "place_name": "Old Moor Street / Dam Street",
      "camera_id": "C12",
      "lens": "Lens1",
      "date": "2026-12-19",
      "name": "C12_Lens1_2026-12-19_12-00_to_13-00.mp4",
      "time_slot": "12:00 \u2013 13:00",
      "url": "https://drive.google.com/file/d/1ksHX0AlWAy_oObanbGK46Ny6ihBanrx8/view",
      "count_mode": "both",
      "line": [
        [
          0.068,
          0.456
        ],
        [
          0.535,
          0.428
        ]
      ],
      "inbound": "down",
      "line_source": "C5 / C12_Lens1 5-Arm O-D Gates (Inbound/Outbound/Internal/External)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.988,
              0.76
            ],
            [
              0.955,
              0.932
            ],
            [
              0.655,
              0.935
            ]
          ],
          "label": "Dam St west (LK050)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.024,
              0.692
            ],
            [
              0.055,
              0.93
            ],
            [
              0.63,
              0.935
            ]
          ],
          "label": "Saunders Pl north (LK047)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.062,
              0.465
            ],
            [
              0.022,
              0.675
            ]
          ],
          "label": "Old Moor St (LK048)"
        },
        {
          "arm": "D",
          "line": [
            [
              0.068,
              0.456
            ],
            [
              0.535,
              0.428
            ]
          ],
          "label": "Dam St east (LK049)"
        },
        {
          "arm": "E",
          "line": [
            [
              0.565,
              0.422
            ],
            [
              0.994,
              0.744
            ]
          ],
          "label": "Saunders Pl south (LK046)"
        }
      ]
    },
    {
      "id": "day4_c12_lens1_20261219_13_14",
      "dataset": "day4",
      "gpu_shard": "day4_a40",
      "place_code": "C5",
      "place_name": "Old Moor Street / Dam Street",
      "camera_id": "C12",
      "lens": "Lens1",
      "date": "2026-12-19",
      "name": "C12_Lens1_2026-12-19_13-00_to_14-00.mp4",
      "time_slot": "13:00 \u2013 14:00",
      "url": "https://drive.google.com/file/d/1eCsbyJuKNg_bG41Z9d34-AcaSOgl5U_r/view",
      "count_mode": "both",
      "line": [
        [
          0.068,
          0.456
        ],
        [
          0.535,
          0.428
        ]
      ],
      "inbound": "down",
      "line_source": "C5 / C12_Lens1 5-Arm O-D Gates (Inbound/Outbound/Internal/External)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.988,
              0.76
            ],
            [
              0.955,
              0.932
            ],
            [
              0.655,
              0.935
            ]
          ],
          "label": "Dam St west (LK050)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.024,
              0.692
            ],
            [
              0.055,
              0.93
            ],
            [
              0.63,
              0.935
            ]
          ],
          "label": "Saunders Pl north (LK047)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.062,
              0.465
            ],
            [
              0.022,
              0.675
            ]
          ],
          "label": "Old Moor St (LK048)"
        },
        {
          "arm": "D",
          "line": [
            [
              0.068,
              0.456
            ],
            [
              0.535,
              0.428
            ]
          ],
          "label": "Dam St east (LK049)"
        },
        {
          "arm": "E",
          "line": [
            [
              0.565,
              0.422
            ],
            [
              0.994,
              0.744
            ]
          ],
          "label": "Saunders Pl south (LK046)"
        }
      ]
    },
    {
      "id": "day4_c12_lens1_20261219_14_15",
      "dataset": "day4",
      "gpu_shard": "day4_a40",
      "place_code": "C5",
      "place_name": "Old Moor Street / Dam Street",
      "camera_id": "C12",
      "lens": "Lens1",
      "date": "2026-12-19",
      "name": "C12_Lens1_2026-12-19_14-00_to_15-00.mp4",
      "time_slot": "14:00 \u2013 15:00",
      "url": "https://drive.google.com/file/d/131jd6fyqtKFVEfU4Po40aA9csC8fifNz/view",
      "count_mode": "both",
      "line": [
        [
          0.068,
          0.456
        ],
        [
          0.535,
          0.428
        ]
      ],
      "inbound": "down",
      "line_source": "C5 / C12_Lens1 5-Arm O-D Gates (Inbound/Outbound/Internal/External)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.988,
              0.76
            ],
            [
              0.955,
              0.932
            ],
            [
              0.655,
              0.935
            ]
          ],
          "label": "Dam St west (LK050)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.024,
              0.692
            ],
            [
              0.055,
              0.93
            ],
            [
              0.63,
              0.935
            ]
          ],
          "label": "Saunders Pl north (LK047)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.062,
              0.465
            ],
            [
              0.022,
              0.675
            ]
          ],
          "label": "Old Moor St (LK048)"
        },
        {
          "arm": "D",
          "line": [
            [
              0.068,
              0.456
            ],
            [
              0.535,
              0.428
            ]
          ],
          "label": "Dam St east (LK049)"
        },
        {
          "arm": "E",
          "line": [
            [
              0.565,
              0.422
            ],
            [
              0.994,
              0.744
            ]
          ],
          "label": "Saunders Pl south (LK046)"
        }
      ]
    },
    {
      "id": "day4_c12_lens1_20261219_15_16",
      "dataset": "day4",
      "gpu_shard": "day4_a40",
      "place_code": "C5",
      "place_name": "Old Moor Street / Dam Street",
      "camera_id": "C12",
      "lens": "Lens1",
      "date": "2026-12-19",
      "name": "C12_Lens1_2026-12-19_15-00_to_16-00.mp4",
      "time_slot": "15:00 \u2013 16:00",
      "url": "https://drive.google.com/file/d/1hd9xIdp0Xdz0NOWBXf8_HOq6-uYEhULF/view",
      "count_mode": "both",
      "line": [
        [
          0.068,
          0.456
        ],
        [
          0.535,
          0.428
        ]
      ],
      "inbound": "down",
      "line_source": "C5 / C12_Lens1 5-Arm O-D Gates (Inbound/Outbound/Internal/External)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.988,
              0.76
            ],
            [
              0.955,
              0.932
            ],
            [
              0.655,
              0.935
            ]
          ],
          "label": "Dam St west (LK050)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.024,
              0.692
            ],
            [
              0.055,
              0.93
            ],
            [
              0.63,
              0.935
            ]
          ],
          "label": "Saunders Pl north (LK047)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.062,
              0.465
            ],
            [
              0.022,
              0.675
            ]
          ],
          "label": "Old Moor St (LK048)"
        },
        {
          "arm": "D",
          "line": [
            [
              0.068,
              0.456
            ],
            [
              0.535,
              0.428
            ]
          ],
          "label": "Dam St east (LK049)"
        },
        {
          "arm": "E",
          "line": [
            [
              0.565,
              0.422
            ],
            [
              0.994,
              0.744
            ]
          ],
          "label": "Saunders Pl south (LK046)"
        }
      ]
    },
    {
      "id": "day4_c12_lens1_20261219_16_17",
      "dataset": "day4",
      "gpu_shard": "day4_a40",
      "place_code": "C5",
      "place_name": "Old Moor Street / Dam Street",
      "camera_id": "C12",
      "lens": "Lens1",
      "date": "2026-12-19",
      "name": "C12_Lens1_2026-12-19_16-00_to_17-00.mp4",
      "time_slot": "16:00 \u2013 17:00",
      "url": "https://drive.google.com/file/d/16aIYHwlUfBj26-_S8-AtYQVU4PhGjZOD/view",
      "count_mode": "both",
      "line": [
        [
          0.068,
          0.456
        ],
        [
          0.535,
          0.428
        ]
      ],
      "inbound": "down",
      "line_source": "C5 / C12_Lens1 5-Arm O-D Gates (Inbound/Outbound/Internal/External)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.988,
              0.76
            ],
            [
              0.955,
              0.932
            ],
            [
              0.655,
              0.935
            ]
          ],
          "label": "Dam St west (LK050)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.024,
              0.692
            ],
            [
              0.055,
              0.93
            ],
            [
              0.63,
              0.935
            ]
          ],
          "label": "Saunders Pl north (LK047)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.062,
              0.465
            ],
            [
              0.022,
              0.675
            ]
          ],
          "label": "Old Moor St (LK048)"
        },
        {
          "arm": "D",
          "line": [
            [
              0.068,
              0.456
            ],
            [
              0.535,
              0.428
            ]
          ],
          "label": "Dam St east (LK049)"
        },
        {
          "arm": "E",
          "line": [
            [
              0.565,
              0.422
            ],
            [
              0.994,
              0.744
            ]
          ],
          "label": "Saunders Pl south (LK046)"
        }
      ]
    },
    {
      "id": "day4_c12_lens1_20261219_17_18",
      "dataset": "day4",
      "gpu_shard": "day4_a40",
      "place_code": "C5",
      "place_name": "Old Moor Street / Dam Street",
      "camera_id": "C12",
      "lens": "Lens1",
      "date": "2026-12-19",
      "name": "C12_Lens1_2026-12-19_17-00_to_18-00.mp4",
      "time_slot": "17:00 \u2013 18:00",
      "url": "https://drive.google.com/file/d/1ihj54Px3HD8HMNb44hd51uYIv_wtJlMF/view",
      "count_mode": "both",
      "line": [
        [
          0.068,
          0.456
        ],
        [
          0.535,
          0.428
        ]
      ],
      "inbound": "down",
      "line_source": "C5 / C12_Lens1 5-Arm O-D Gates (Inbound/Outbound/Internal/External)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.988,
              0.76
            ],
            [
              0.955,
              0.932
            ],
            [
              0.655,
              0.935
            ]
          ],
          "label": "Dam St west (LK050)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.024,
              0.692
            ],
            [
              0.055,
              0.93
            ],
            [
              0.63,
              0.935
            ]
          ],
          "label": "Saunders Pl north (LK047)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.062,
              0.465
            ],
            [
              0.022,
              0.675
            ]
          ],
          "label": "Old Moor St (LK048)"
        },
        {
          "arm": "D",
          "line": [
            [
              0.068,
              0.456
            ],
            [
              0.535,
              0.428
            ]
          ],
          "label": "Dam St east (LK049)"
        },
        {
          "arm": "E",
          "line": [
            [
              0.565,
              0.422
            ],
            [
              0.994,
              0.744
            ]
          ],
          "label": "Saunders Pl south (LK046)"
        }
      ]
    },
    {
      "id": "day4_c12_lens1_20261219_18_19",
      "dataset": "day4",
      "gpu_shard": "day4_a40",
      "place_code": "C5",
      "place_name": "Old Moor Street / Dam Street",
      "camera_id": "C12",
      "lens": "Lens1",
      "date": "2026-12-19",
      "name": "C12_Lens1_2026-12-19_18-00_to_19-00.mp4",
      "time_slot": "18:00 \u2013 19:00",
      "url": "https://drive.google.com/file/d/1JcqTD360DCURK8u9Wvf9g9lJ4neLav__/view",
      "count_mode": "both",
      "line": [
        [
          0.068,
          0.456
        ],
        [
          0.535,
          0.428
        ]
      ],
      "inbound": "down",
      "line_source": "C5 / C12_Lens1 5-Arm O-D Gates (Inbound/Outbound/Internal/External)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.988,
              0.76
            ],
            [
              0.955,
              0.932
            ],
            [
              0.655,
              0.935
            ]
          ],
          "label": "Dam St west (LK050)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.024,
              0.692
            ],
            [
              0.055,
              0.93
            ],
            [
              0.63,
              0.935
            ]
          ],
          "label": "Saunders Pl north (LK047)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.062,
              0.465
            ],
            [
              0.022,
              0.675
            ]
          ],
          "label": "Old Moor St (LK048)"
        },
        {
          "arm": "D",
          "line": [
            [
              0.068,
              0.456
            ],
            [
              0.535,
              0.428
            ]
          ],
          "label": "Dam St east (LK049)"
        },
        {
          "arm": "E",
          "line": [
            [
              0.565,
              0.422
            ],
            [
              0.994,
              0.744
            ]
          ],
          "label": "Saunders Pl south (LK046)"
        }
      ]
    },
    {
      "id": "day4_c15_lens1_20261219_07_08",
      "dataset": "day4",
      "gpu_shard": "day4_a40",
      "place_code": "C6",
      "place_name": "New Moor Street / Saunders Place",
      "camera_id": "C15",
      "lens": "Lens1",
      "date": "2026-12-19",
      "name": "C15_Lens1_2026-12-19_07-00_to_08-00.mp4",
      "time_slot": "07:00 \u2013 08:00",
      "url": "https://drive.google.com/file/d/18KIhd2C_bWSuD6N8e5o5KQTC1g8t_l4h/view",
      "count_mode": "both",
      "line": [
        [
          0.008,
          0.845
        ],
        [
          0.445,
          0.655
        ]
      ],
      "inbound": "down",
      "line_source": "C6 / C15_Lens1 Calibrated New Moor St Corridor Boundary (Kerb-to-Kerb)",
      "gates": []
    },
    {
      "id": "day4_c15_lens1_20261219_08_09",
      "dataset": "day4",
      "gpu_shard": "day4_a40",
      "place_code": "C6",
      "place_name": "New Moor Street / Saunders Place",
      "camera_id": "C15",
      "lens": "Lens1",
      "date": "2026-12-19",
      "name": "C15_Lens1_2026-12-19_08-00_to_09-00.mp4",
      "time_slot": "08:00 \u2013 09:00",
      "url": "https://drive.google.com/file/d/1WrePK3QWHjuNmB14LD1DhRpHCRBGE_01/view",
      "count_mode": "both",
      "line": [
        [
          0.008,
          0.845
        ],
        [
          0.445,
          0.655
        ]
      ],
      "inbound": "down",
      "line_source": "C6 / C15_Lens1 Calibrated New Moor St Corridor Boundary (Kerb-to-Kerb)",
      "gates": []
    },
    {
      "id": "day4_c15_lens1_20261219_09_10",
      "dataset": "day4",
      "gpu_shard": "day4_a40",
      "place_code": "C6",
      "place_name": "New Moor Street / Saunders Place",
      "camera_id": "C15",
      "lens": "Lens1",
      "date": "2026-12-19",
      "name": "C15_Lens1_2026-12-19_09-00_to_10-00.mp4",
      "time_slot": "09:00 \u2013 10:00",
      "url": "https://drive.google.com/file/d/1hDPkVVmFX6klkDqmIHWUaBH7Kq7AR3eD/view",
      "count_mode": "both",
      "line": [
        [
          0.008,
          0.845
        ],
        [
          0.445,
          0.655
        ]
      ],
      "inbound": "down",
      "line_source": "C6 / C15_Lens1 Calibrated New Moor St Corridor Boundary (Kerb-to-Kerb)",
      "gates": []
    },
    {
      "id": "day4_c15_lens1_20261219_10_11",
      "dataset": "day4",
      "gpu_shard": "day4_a40",
      "place_code": "C6",
      "place_name": "New Moor Street / Saunders Place",
      "camera_id": "C15",
      "lens": "Lens1",
      "date": "2026-12-19",
      "name": "C15_Lens1_2026-12-19_10-00_to_11-00.mp4",
      "time_slot": "10:00 \u2013 11:00",
      "url": "https://drive.google.com/file/d/1aimeQjF0a3W1EDl96mcrOEKhd5lDBzUR/view",
      "count_mode": "both",
      "line": [
        [
          0.008,
          0.845
        ],
        [
          0.445,
          0.655
        ]
      ],
      "inbound": "down",
      "line_source": "C6 / C15_Lens1 Calibrated New Moor St Corridor Boundary (Kerb-to-Kerb)",
      "gates": []
    },
    {
      "id": "day4_c15_lens1_20261219_11_12",
      "dataset": "day4",
      "gpu_shard": "day4_a40",
      "place_code": "C6",
      "place_name": "New Moor Street / Saunders Place",
      "camera_id": "C15",
      "lens": "Lens1",
      "date": "2026-12-19",
      "name": "C15_Lens1_2026-12-19_11-00_to_12-00.mp4",
      "time_slot": "11:00 \u2013 12:00",
      "url": "https://drive.google.com/file/d/15tM8Jyv822Lt_z3zqualLb_8gP1Qc3jr/view",
      "count_mode": "both",
      "line": [
        [
          0.008,
          0.845
        ],
        [
          0.445,
          0.655
        ]
      ],
      "inbound": "down",
      "line_source": "C6 / C15_Lens1 Calibrated New Moor St Corridor Boundary (Kerb-to-Kerb)",
      "gates": []
    },
    {
      "id": "day4_c15_lens1_20261219_12_13",
      "dataset": "day4",
      "gpu_shard": "day4_a40",
      "place_code": "C6",
      "place_name": "New Moor Street / Saunders Place",
      "camera_id": "C15",
      "lens": "Lens1",
      "date": "2026-12-19",
      "name": "C15_Lens1_2026-12-19_12-00_to_13-00.mp4",
      "time_slot": "12:00 \u2013 13:00",
      "url": "https://drive.google.com/file/d/1JLGMR4HNz8DQft9mH4GrpbVT2zWwGzk0/view",
      "count_mode": "both",
      "line": [
        [
          0.008,
          0.845
        ],
        [
          0.445,
          0.655
        ]
      ],
      "inbound": "down",
      "line_source": "C6 / C15_Lens1 Calibrated New Moor St Corridor Boundary (Kerb-to-Kerb)",
      "gates": []
    },
    {
      "id": "day4_c15_lens1_20261219_13_14",
      "dataset": "day4",
      "gpu_shard": "day4_a40",
      "place_code": "C6",
      "place_name": "New Moor Street / Saunders Place",
      "camera_id": "C15",
      "lens": "Lens1",
      "date": "2026-12-19",
      "name": "C15_Lens1_2026-12-19_13-00_to_14-00.mp4",
      "time_slot": "13:00 \u2013 14:00",
      "url": "https://drive.google.com/file/d/1PhLVV90ypxERIfC1Sp22Eq5td6oDRktH/view",
      "count_mode": "both",
      "line": [
        [
          0.008,
          0.845
        ],
        [
          0.445,
          0.655
        ]
      ],
      "inbound": "down",
      "line_source": "C6 / C15_Lens1 Calibrated New Moor St Corridor Boundary (Kerb-to-Kerb)",
      "gates": []
    },
    {
      "id": "day4_c15_lens1_20261219_14_15",
      "dataset": "day4",
      "gpu_shard": "day4_a40",
      "place_code": "C6",
      "place_name": "New Moor Street / Saunders Place",
      "camera_id": "C15",
      "lens": "Lens1",
      "date": "2026-12-19",
      "name": "C15_Lens1_2026-12-19_14-00_to_15-00.mp4",
      "time_slot": "14:00 \u2013 15:00",
      "url": "https://drive.google.com/file/d/1azk7bqsN9THkCB5JbF7yDdwREvtHQN1a/view",
      "count_mode": "both",
      "line": [
        [
          0.008,
          0.845
        ],
        [
          0.445,
          0.655
        ]
      ],
      "inbound": "down",
      "line_source": "C6 / C15_Lens1 Calibrated New Moor St Corridor Boundary (Kerb-to-Kerb)",
      "gates": []
    },
    {
      "id": "day4_c15_lens1_20261219_15_16",
      "dataset": "day4",
      "gpu_shard": "day4_a40",
      "place_code": "C6",
      "place_name": "New Moor Street / Saunders Place",
      "camera_id": "C15",
      "lens": "Lens1",
      "date": "2026-12-19",
      "name": "C15_Lens1_2026-12-19_15-00_to_16-00.mp4",
      "time_slot": "15:00 \u2013 16:00",
      "url": "https://drive.google.com/file/d/1E_luUjThJl1SpSkUcqZfD-Ey4SY_rD-I/view",
      "count_mode": "both",
      "line": [
        [
          0.008,
          0.845
        ],
        [
          0.445,
          0.655
        ]
      ],
      "inbound": "down",
      "line_source": "C6 / C15_Lens1 Calibrated New Moor St Corridor Boundary (Kerb-to-Kerb)",
      "gates": []
    },
    {
      "id": "day4_c15_lens1_20261219_16_17",
      "dataset": "day4",
      "gpu_shard": "day4_a40",
      "place_code": "C6",
      "place_name": "New Moor Street / Saunders Place",
      "camera_id": "C15",
      "lens": "Lens1",
      "date": "2026-12-19",
      "name": "C15_Lens1_2026-12-19_16-00_to_17-00.mp4",
      "time_slot": "16:00 \u2013 17:00",
      "url": "https://drive.google.com/file/d/1rzo_jRIniLXudDZfKRr67d13OMtsNuxy/view",
      "count_mode": "both",
      "line": [
        [
          0.008,
          0.845
        ],
        [
          0.445,
          0.655
        ]
      ],
      "inbound": "down",
      "line_source": "C6 / C15_Lens1 Calibrated New Moor St Corridor Boundary (Kerb-to-Kerb)",
      "gates": []
    },
    {
      "id": "day4_c15_lens1_20261219_17_18",
      "dataset": "day4",
      "gpu_shard": "day4_a40",
      "place_code": "C6",
      "place_name": "New Moor Street / Saunders Place",
      "camera_id": "C15",
      "lens": "Lens1",
      "date": "2026-12-19",
      "name": "C15_Lens1_2026-12-19_17-00_to_18-00.mp4",
      "time_slot": "17:00 \u2013 18:00",
      "url": "https://drive.google.com/file/d/1NUvz_HvYOTXpmDs0yr6r214UEslop1xY/view",
      "count_mode": "both",
      "line": [
        [
          0.008,
          0.845
        ],
        [
          0.445,
          0.655
        ]
      ],
      "inbound": "down",
      "line_source": "C6 / C15_Lens1 Calibrated New Moor St Corridor Boundary (Kerb-to-Kerb)",
      "gates": []
    },
    {
      "id": "day4_c15_lens1_20261219_18_19",
      "dataset": "day4",
      "gpu_shard": "day4_a40",
      "place_code": "C6",
      "place_name": "New Moor Street / Saunders Place",
      "camera_id": "C15",
      "lens": "Lens1",
      "date": "2026-12-19",
      "name": "C15_Lens1_2026-12-19_18-00_to_19-00.mp4",
      "time_slot": "18:00 \u2013 19:00",
      "url": "https://drive.google.com/file/d/1_vQ6v8Upmoly1E7cAzrZ4ig3Kd3wnrdP/view",
      "count_mode": "both",
      "line": [
        [
          0.008,
          0.845
        ],
        [
          0.445,
          0.655
        ]
      ],
      "inbound": "down",
      "line_source": "C6 / C15_Lens1 Calibrated New Moor St Corridor Boundary (Kerb-to-Kerb)",
      "gates": []
    },
    {
      "id": "day4_c4_lens1_20261219_07_08",
      "dataset": "day4",
      "gpu_shard": "day4_a40",
      "place_code": "C7",
      "place_name": "Central Road / Saunders Place",
      "camera_id": "C4",
      "lens": "Lens1",
      "date": "2026-12-19",
      "name": "C4_Lens1_2026-12-19_07-00_to_08-00.mp4",
      "time_slot": "07:00 \u2013 08:00",
      "url": "https://drive.google.com/file/d/1eGOoHy8BOtQfzYbRjPArMhsbkcPpJaUV/view",
      "count_mode": "inbound",
      "line": [
        [
          0.135,
          0.555
        ],
        [
          0.165,
          0.998
        ]
      ],
      "inbound": "right",
      "line_source": "C7 / C4_Lens1 3-Arm O-D Gates (Inbound/Internal)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.135,
              0.555
            ],
            [
              0.165,
              0.998
            ]
          ],
          "label": "Central Rd east (LK054)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.148,
              0.542
            ],
            [
              0.785,
              0.518
            ]
          ],
          "label": "Saunders Pl (LK051)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.815,
              0.53
            ],
            [
              0.855,
              0.998
            ]
          ],
          "label": "Central Rd west (LK033)"
        }
      ]
    },
    {
      "id": "day4_c4_lens1_20261219_08_09",
      "dataset": "day4",
      "gpu_shard": "day4_a40",
      "place_code": "C7",
      "place_name": "Central Road / Saunders Place",
      "camera_id": "C4",
      "lens": "Lens1",
      "date": "2026-12-19",
      "name": "C4_Lens1_2026-12-19_08-00_to_09-00.mp4",
      "time_slot": "08:00 \u2013 09:00",
      "url": "https://drive.google.com/file/d/1E_gXmpMKueBrJhxrohm1TbBukhqA76K1/view",
      "count_mode": "inbound",
      "line": [
        [
          0.135,
          0.555
        ],
        [
          0.165,
          0.998
        ]
      ],
      "inbound": "right",
      "line_source": "C7 / C4_Lens1 3-Arm O-D Gates (Inbound/Internal)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.135,
              0.555
            ],
            [
              0.165,
              0.998
            ]
          ],
          "label": "Central Rd east (LK054)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.148,
              0.542
            ],
            [
              0.785,
              0.518
            ]
          ],
          "label": "Saunders Pl (LK051)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.815,
              0.53
            ],
            [
              0.855,
              0.998
            ]
          ],
          "label": "Central Rd west (LK033)"
        }
      ]
    },
    {
      "id": "day4_c4_lens1_20261219_09_10",
      "dataset": "day4",
      "gpu_shard": "day4_a40",
      "place_code": "C7",
      "place_name": "Central Road / Saunders Place",
      "camera_id": "C4",
      "lens": "Lens1",
      "date": "2026-12-19",
      "name": "C4_Lens1_2026-12-19_09-00_to_10-00.mp4",
      "time_slot": "09:00 \u2013 10:00",
      "url": "https://drive.google.com/file/d/1OEmNXuFDYL9uiRaHuJCwL2knIlRcm40k/view",
      "count_mode": "inbound",
      "line": [
        [
          0.135,
          0.555
        ],
        [
          0.165,
          0.998
        ]
      ],
      "inbound": "right",
      "line_source": "C7 / C4_Lens1 3-Arm O-D Gates (Inbound/Internal)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.135,
              0.555
            ],
            [
              0.165,
              0.998
            ]
          ],
          "label": "Central Rd east (LK054)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.148,
              0.542
            ],
            [
              0.785,
              0.518
            ]
          ],
          "label": "Saunders Pl (LK051)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.815,
              0.53
            ],
            [
              0.855,
              0.998
            ]
          ],
          "label": "Central Rd west (LK033)"
        }
      ]
    },
    {
      "id": "day4_c4_lens1_20261219_10_11",
      "dataset": "day4",
      "gpu_shard": "day4_a40",
      "place_code": "C7",
      "place_name": "Central Road / Saunders Place",
      "camera_id": "C4",
      "lens": "Lens1",
      "date": "2026-12-19",
      "name": "C4_Lens1_2026-12-19_10-00_to_11-00.mp4",
      "time_slot": "10:00 \u2013 11:00",
      "url": "https://drive.google.com/file/d/1tc4bMmki1iklVInIBjuomH61jdXqEVEo/view",
      "count_mode": "inbound",
      "line": [
        [
          0.135,
          0.555
        ],
        [
          0.165,
          0.998
        ]
      ],
      "inbound": "right",
      "line_source": "C7 / C4_Lens1 3-Arm O-D Gates (Inbound/Internal)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.135,
              0.555
            ],
            [
              0.165,
              0.998
            ]
          ],
          "label": "Central Rd east (LK054)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.148,
              0.542
            ],
            [
              0.785,
              0.518
            ]
          ],
          "label": "Saunders Pl (LK051)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.815,
              0.53
            ],
            [
              0.855,
              0.998
            ]
          ],
          "label": "Central Rd west (LK033)"
        }
      ]
    },
    {
      "id": "day4_c4_lens1_20261219_11_12",
      "dataset": "day4",
      "gpu_shard": "day4_a40",
      "place_code": "C7",
      "place_name": "Central Road / Saunders Place",
      "camera_id": "C4",
      "lens": "Lens1",
      "date": "2026-12-19",
      "name": "C4_Lens1_2026-12-19_11-00_to_12-00.mp4",
      "time_slot": "11:00 \u2013 12:00",
      "url": "https://drive.google.com/file/d/1pvmLX5MppgdqVQSt4LFnhZgazV18367r/view",
      "count_mode": "inbound",
      "line": [
        [
          0.135,
          0.555
        ],
        [
          0.165,
          0.998
        ]
      ],
      "inbound": "right",
      "line_source": "C7 / C4_Lens1 3-Arm O-D Gates (Inbound/Internal)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.135,
              0.555
            ],
            [
              0.165,
              0.998
            ]
          ],
          "label": "Central Rd east (LK054)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.148,
              0.542
            ],
            [
              0.785,
              0.518
            ]
          ],
          "label": "Saunders Pl (LK051)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.815,
              0.53
            ],
            [
              0.855,
              0.998
            ]
          ],
          "label": "Central Rd west (LK033)"
        }
      ]
    },
    {
      "id": "day4_c4_lens1_20261219_12_13",
      "dataset": "day4",
      "gpu_shard": "day4_a40",
      "place_code": "C7",
      "place_name": "Central Road / Saunders Place",
      "camera_id": "C4",
      "lens": "Lens1",
      "date": "2026-12-19",
      "name": "C4_Lens1_2026-12-19_12-00_to_13-00.mp4",
      "time_slot": "12:00 \u2013 13:00",
      "url": "https://drive.google.com/file/d/1wILD5MNlVsvAs_gsGxZ06euZ80O-c2Mg/view",
      "count_mode": "inbound",
      "line": [
        [
          0.135,
          0.555
        ],
        [
          0.165,
          0.998
        ]
      ],
      "inbound": "right",
      "line_source": "C7 / C4_Lens1 3-Arm O-D Gates (Inbound/Internal)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.135,
              0.555
            ],
            [
              0.165,
              0.998
            ]
          ],
          "label": "Central Rd east (LK054)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.148,
              0.542
            ],
            [
              0.785,
              0.518
            ]
          ],
          "label": "Saunders Pl (LK051)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.815,
              0.53
            ],
            [
              0.855,
              0.998
            ]
          ],
          "label": "Central Rd west (LK033)"
        }
      ]
    },
    {
      "id": "day4_c4_lens1_20261219_13_14",
      "dataset": "day4",
      "gpu_shard": "day4_a40",
      "place_code": "C7",
      "place_name": "Central Road / Saunders Place",
      "camera_id": "C4",
      "lens": "Lens1",
      "date": "2026-12-19",
      "name": "C4_Lens1_2026-12-19_13-00_to_14-00.mp4",
      "time_slot": "13:00 \u2013 14:00",
      "url": "https://drive.google.com/file/d/1VrmBwow2H-Oorhv6UPPc8raF-AuulXQJ/view",
      "count_mode": "inbound",
      "line": [
        [
          0.135,
          0.555
        ],
        [
          0.165,
          0.998
        ]
      ],
      "inbound": "right",
      "line_source": "C7 / C4_Lens1 3-Arm O-D Gates (Inbound/Internal)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.135,
              0.555
            ],
            [
              0.165,
              0.998
            ]
          ],
          "label": "Central Rd east (LK054)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.148,
              0.542
            ],
            [
              0.785,
              0.518
            ]
          ],
          "label": "Saunders Pl (LK051)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.815,
              0.53
            ],
            [
              0.855,
              0.998
            ]
          ],
          "label": "Central Rd west (LK033)"
        }
      ]
    },
    {
      "id": "day4_c4_lens1_20261219_14_15",
      "dataset": "day4",
      "gpu_shard": "day4_rtx4090",
      "place_code": "C7",
      "place_name": "Central Road / Saunders Place",
      "camera_id": "C4",
      "lens": "Lens1",
      "date": "2026-12-19",
      "name": "C4_Lens1_2026-12-19_14-00_to_15-00.mp4",
      "time_slot": "14:00 \u2013 15:00",
      "url": "https://drive.google.com/file/d/1mzC1vc2KPcXaD-ZpvYQtLqofgCm7fqLg/view",
      "count_mode": "inbound",
      "line": [
        [
          0.135,
          0.555
        ],
        [
          0.165,
          0.998
        ]
      ],
      "inbound": "right",
      "line_source": "C7 / C4_Lens1 3-Arm O-D Gates (Inbound/Internal)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.135,
              0.555
            ],
            [
              0.165,
              0.998
            ]
          ],
          "label": "Central Rd east (LK054)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.148,
              0.542
            ],
            [
              0.785,
              0.518
            ]
          ],
          "label": "Saunders Pl (LK051)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.815,
              0.53
            ],
            [
              0.855,
              0.998
            ]
          ],
          "label": "Central Rd west (LK033)"
        }
      ]
    },
    {
      "id": "day4_c4_lens1_20261219_15_16",
      "dataset": "day4",
      "gpu_shard": "day4_rtx4090",
      "place_code": "C7",
      "place_name": "Central Road / Saunders Place",
      "camera_id": "C4",
      "lens": "Lens1",
      "date": "2026-12-19",
      "name": "C4_Lens1_2026-12-19_15-00_to_16-00.mp4",
      "time_slot": "15:00 \u2013 16:00",
      "url": "https://drive.google.com/file/d/1_GQoLdf3TklmPahWiuP3IW1TKnqLLBIJ/view",
      "count_mode": "inbound",
      "line": [
        [
          0.135,
          0.555
        ],
        [
          0.165,
          0.998
        ]
      ],
      "inbound": "right",
      "line_source": "C7 / C4_Lens1 3-Arm O-D Gates (Inbound/Internal)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.135,
              0.555
            ],
            [
              0.165,
              0.998
            ]
          ],
          "label": "Central Rd east (LK054)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.148,
              0.542
            ],
            [
              0.785,
              0.518
            ]
          ],
          "label": "Saunders Pl (LK051)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.815,
              0.53
            ],
            [
              0.855,
              0.998
            ]
          ],
          "label": "Central Rd west (LK033)"
        }
      ]
    },
    {
      "id": "day4_c4_lens1_20261219_16_17",
      "dataset": "day4",
      "gpu_shard": "day4_rtx4090",
      "place_code": "C7",
      "place_name": "Central Road / Saunders Place",
      "camera_id": "C4",
      "lens": "Lens1",
      "date": "2026-12-19",
      "name": "C4_Lens1_2026-12-19_16-00_to_17-00.mp4",
      "time_slot": "16:00 \u2013 17:00",
      "url": "https://drive.google.com/file/d/1YZqSyxdGlyL_q7E9l7SIFqgraMbFISrQ/view",
      "count_mode": "inbound",
      "line": [
        [
          0.135,
          0.555
        ],
        [
          0.165,
          0.998
        ]
      ],
      "inbound": "right",
      "line_source": "C7 / C4_Lens1 3-Arm O-D Gates (Inbound/Internal)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.135,
              0.555
            ],
            [
              0.165,
              0.998
            ]
          ],
          "label": "Central Rd east (LK054)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.148,
              0.542
            ],
            [
              0.785,
              0.518
            ]
          ],
          "label": "Saunders Pl (LK051)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.815,
              0.53
            ],
            [
              0.855,
              0.998
            ]
          ],
          "label": "Central Rd west (LK033)"
        }
      ]
    },
    {
      "id": "day4_c4_lens1_20261219_17_18",
      "dataset": "day4",
      "gpu_shard": "day4_rtx4090",
      "place_code": "C7",
      "place_name": "Central Road / Saunders Place",
      "camera_id": "C4",
      "lens": "Lens1",
      "date": "2026-12-19",
      "name": "C4_Lens1_2026-12-19_17-00_to_18-00.mp4",
      "time_slot": "17:00 \u2013 18:00",
      "url": "https://drive.google.com/file/d/1fJUWGZnLLetXXdN_L3YaYqYImbNbXpuS/view",
      "count_mode": "inbound",
      "line": [
        [
          0.135,
          0.555
        ],
        [
          0.165,
          0.998
        ]
      ],
      "inbound": "right",
      "line_source": "C7 / C4_Lens1 3-Arm O-D Gates (Inbound/Internal)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.135,
              0.555
            ],
            [
              0.165,
              0.998
            ]
          ],
          "label": "Central Rd east (LK054)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.148,
              0.542
            ],
            [
              0.785,
              0.518
            ]
          ],
          "label": "Saunders Pl (LK051)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.815,
              0.53
            ],
            [
              0.855,
              0.998
            ]
          ],
          "label": "Central Rd west (LK033)"
        }
      ]
    },
    {
      "id": "day4_c14_lens2_20261219_07_08",
      "dataset": "day4",
      "gpu_shard": "day4_rtx4090",
      "place_code": "C9",
      "place_name": "Sir Ratnajothi Saravanamuttu Mawatha / St Paul's Mawatha (also S6)",
      "camera_id": "C14",
      "lens": "Lens2",
      "date": "2026-12-19",
      "name": "C14_Lens2_2026-12-19_07-00_to_08-00.mp4",
      "time_slot": "07:00 \u2013 08:00",
      "url": "https://drive.google.com/file/d/1a4Yntj3QNxeL_CUTgid598FhVIg7k3Dt/view",
      "count_mode": "outbound",
      "line": [
        [
          0.025,
          0.72
        ],
        [
          0.555,
          0.895
        ]
      ],
      "inbound": "up",
      "line_source": "C9 / C14_Lens2 3-Arm O-D Gates (Outbound/Internal)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.195,
              0.315
            ],
            [
              0.735,
              0.355
            ]
          ],
          "label": "Sir Ratnajothi Mw west (LK034)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.755,
              0.375
            ],
            [
              0.655,
              0.685
            ]
          ],
          "label": "St Paul's Mw (LK055)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.025,
              0.72
            ],
            [
              0.555,
              0.895
            ]
          ],
          "label": "Sir Ratnajothi Mw east (LK056)"
        }
      ]
    },
    {
      "id": "day4_c14_lens2_20261219_08_09",
      "dataset": "day4",
      "gpu_shard": "day4_rtx4090",
      "place_code": "C9",
      "place_name": "Sir Ratnajothi Saravanamuttu Mawatha / St Paul's Mawatha (also S6)",
      "camera_id": "C14",
      "lens": "Lens2",
      "date": "2026-12-19",
      "name": "C14_Lens2_2026-12-19_08-00_to_09-00.mp4",
      "time_slot": "08:00 \u2013 09:00",
      "url": "https://drive.google.com/file/d/14ONRwvMZ-FJeQY48CaNqHtzmDjCQNMTT/view",
      "count_mode": "outbound",
      "line": [
        [
          0.025,
          0.72
        ],
        [
          0.555,
          0.895
        ]
      ],
      "inbound": "up",
      "line_source": "C9 / C14_Lens2 3-Arm O-D Gates (Outbound/Internal)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.195,
              0.315
            ],
            [
              0.735,
              0.355
            ]
          ],
          "label": "Sir Ratnajothi Mw west (LK034)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.755,
              0.375
            ],
            [
              0.655,
              0.685
            ]
          ],
          "label": "St Paul's Mw (LK055)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.025,
              0.72
            ],
            [
              0.555,
              0.895
            ]
          ],
          "label": "Sir Ratnajothi Mw east (LK056)"
        }
      ]
    },
    {
      "id": "day4_c14_lens2_20261219_09_10",
      "dataset": "day4",
      "gpu_shard": "day4_rtx4090",
      "place_code": "C9",
      "place_name": "Sir Ratnajothi Saravanamuttu Mawatha / St Paul's Mawatha (also S6)",
      "camera_id": "C14",
      "lens": "Lens2",
      "date": "2026-12-19",
      "name": "C14_Lens2_2026-12-19_09-00_to_10-00.mp4",
      "time_slot": "09:00 \u2013 10:00",
      "url": "https://drive.google.com/file/d/14eGVLC6qOpSmXU3mG4zs6Pg8FYlNSofY/view",
      "count_mode": "outbound",
      "line": [
        [
          0.025,
          0.72
        ],
        [
          0.555,
          0.895
        ]
      ],
      "inbound": "up",
      "line_source": "C9 / C14_Lens2 3-Arm O-D Gates (Outbound/Internal)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.195,
              0.315
            ],
            [
              0.735,
              0.355
            ]
          ],
          "label": "Sir Ratnajothi Mw west (LK034)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.755,
              0.375
            ],
            [
              0.655,
              0.685
            ]
          ],
          "label": "St Paul's Mw (LK055)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.025,
              0.72
            ],
            [
              0.555,
              0.895
            ]
          ],
          "label": "Sir Ratnajothi Mw east (LK056)"
        }
      ]
    },
    {
      "id": "day4_c14_lens2_20261219_10_11",
      "dataset": "day4",
      "gpu_shard": "day4_rtx4090",
      "place_code": "C9",
      "place_name": "Sir Ratnajothi Saravanamuttu Mawatha / St Paul's Mawatha (also S6)",
      "camera_id": "C14",
      "lens": "Lens2",
      "date": "2026-12-19",
      "name": "C14_Lens2_2026-12-19_10-00_to_11-00.mp4",
      "time_slot": "10:00 \u2013 11:00",
      "url": "https://drive.google.com/file/d/1SfEv0lK-04VWP3wobn8zDlhJF6SsKRay/view",
      "count_mode": "outbound",
      "line": [
        [
          0.025,
          0.72
        ],
        [
          0.555,
          0.895
        ]
      ],
      "inbound": "up",
      "line_source": "C9 / C14_Lens2 3-Arm O-D Gates (Outbound/Internal)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.195,
              0.315
            ],
            [
              0.735,
              0.355
            ]
          ],
          "label": "Sir Ratnajothi Mw west (LK034)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.755,
              0.375
            ],
            [
              0.655,
              0.685
            ]
          ],
          "label": "St Paul's Mw (LK055)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.025,
              0.72
            ],
            [
              0.555,
              0.895
            ]
          ],
          "label": "Sir Ratnajothi Mw east (LK056)"
        }
      ]
    },
    {
      "id": "day4_c14_lens2_20261219_11_12",
      "dataset": "day4",
      "gpu_shard": "day4_rtx4090",
      "place_code": "C9",
      "place_name": "Sir Ratnajothi Saravanamuttu Mawatha / St Paul's Mawatha (also S6)",
      "camera_id": "C14",
      "lens": "Lens2",
      "date": "2026-12-19",
      "name": "C14_Lens2_2026-12-19_11-00_to_12-00.mp4",
      "time_slot": "11:00 \u2013 12:00",
      "url": "https://drive.google.com/file/d/1L_XBtCicnvXyG2qFxM5mjQBmy2Agc8TQ/view",
      "count_mode": "outbound",
      "line": [
        [
          0.025,
          0.72
        ],
        [
          0.555,
          0.895
        ]
      ],
      "inbound": "up",
      "line_source": "C9 / C14_Lens2 3-Arm O-D Gates (Outbound/Internal)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.195,
              0.315
            ],
            [
              0.735,
              0.355
            ]
          ],
          "label": "Sir Ratnajothi Mw west (LK034)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.755,
              0.375
            ],
            [
              0.655,
              0.685
            ]
          ],
          "label": "St Paul's Mw (LK055)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.025,
              0.72
            ],
            [
              0.555,
              0.895
            ]
          ],
          "label": "Sir Ratnajothi Mw east (LK056)"
        }
      ]
    },
    {
      "id": "day4_c14_lens2_20261219_12_13",
      "dataset": "day4",
      "gpu_shard": "day4_rtx4090",
      "place_code": "C9",
      "place_name": "Sir Ratnajothi Saravanamuttu Mawatha / St Paul's Mawatha (also S6)",
      "camera_id": "C14",
      "lens": "Lens2",
      "date": "2026-12-19",
      "name": "C14_Lens2_2026-12-19_12-00_to_13-00.mp4",
      "time_slot": "12:00 \u2013 13:00",
      "url": "https://drive.google.com/file/d/11KwcUdYil-py6L311FwaiTb8IrRDrtnz/view",
      "count_mode": "outbound",
      "line": [
        [
          0.025,
          0.72
        ],
        [
          0.555,
          0.895
        ]
      ],
      "inbound": "up",
      "line_source": "C9 / C14_Lens2 3-Arm O-D Gates (Outbound/Internal)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.195,
              0.315
            ],
            [
              0.735,
              0.355
            ]
          ],
          "label": "Sir Ratnajothi Mw west (LK034)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.755,
              0.375
            ],
            [
              0.655,
              0.685
            ]
          ],
          "label": "St Paul's Mw (LK055)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.025,
              0.72
            ],
            [
              0.555,
              0.895
            ]
          ],
          "label": "Sir Ratnajothi Mw east (LK056)"
        }
      ]
    },
    {
      "id": "day4_c14_lens2_20261219_13_14",
      "dataset": "day4",
      "gpu_shard": "day4_rtx4090",
      "place_code": "C9",
      "place_name": "Sir Ratnajothi Saravanamuttu Mawatha / St Paul's Mawatha (also S6)",
      "camera_id": "C14",
      "lens": "Lens2",
      "date": "2026-12-19",
      "name": "C14_Lens2_2026-12-19_13-00_to_14-00.mp4",
      "time_slot": "13:00 \u2013 14:00",
      "url": "https://drive.google.com/file/d/1iXarnCGPJ7UIGY3TRk_GN2z14Y9UkOJT/view",
      "count_mode": "outbound",
      "line": [
        [
          0.025,
          0.72
        ],
        [
          0.555,
          0.895
        ]
      ],
      "inbound": "up",
      "line_source": "C9 / C14_Lens2 3-Arm O-D Gates (Outbound/Internal)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.195,
              0.315
            ],
            [
              0.735,
              0.355
            ]
          ],
          "label": "Sir Ratnajothi Mw west (LK034)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.755,
              0.375
            ],
            [
              0.655,
              0.685
            ]
          ],
          "label": "St Paul's Mw (LK055)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.025,
              0.72
            ],
            [
              0.555,
              0.895
            ]
          ],
          "label": "Sir Ratnajothi Mw east (LK056)"
        }
      ]
    },
    {
      "id": "day4_c14_lens2_20261219_14_15",
      "dataset": "day4",
      "gpu_shard": "day4_rtx4090",
      "place_code": "C9",
      "place_name": "Sir Ratnajothi Saravanamuttu Mawatha / St Paul's Mawatha (also S6)",
      "camera_id": "C14",
      "lens": "Lens2",
      "date": "2026-12-19",
      "name": "C14_Lens2_2026-12-19_14-00_to_15-00.mp4",
      "time_slot": "14:00 \u2013 15:00",
      "url": "https://drive.google.com/file/d/19veLbUWdXK82xolhjEiiS_BS-i8RmZp-/view",
      "count_mode": "outbound",
      "line": [
        [
          0.025,
          0.72
        ],
        [
          0.555,
          0.895
        ]
      ],
      "inbound": "up",
      "line_source": "C9 / C14_Lens2 3-Arm O-D Gates (Outbound/Internal)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.195,
              0.315
            ],
            [
              0.735,
              0.355
            ]
          ],
          "label": "Sir Ratnajothi Mw west (LK034)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.755,
              0.375
            ],
            [
              0.655,
              0.685
            ]
          ],
          "label": "St Paul's Mw (LK055)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.025,
              0.72
            ],
            [
              0.555,
              0.895
            ]
          ],
          "label": "Sir Ratnajothi Mw east (LK056)"
        }
      ]
    },
    {
      "id": "day4_c14_lens2_20261219_15_16",
      "dataset": "day4",
      "gpu_shard": "day4_rtx4090",
      "place_code": "C9",
      "place_name": "Sir Ratnajothi Saravanamuttu Mawatha / St Paul's Mawatha (also S6)",
      "camera_id": "C14",
      "lens": "Lens2",
      "date": "2026-12-19",
      "name": "C14_Lens2_2026-12-19_15-00_to_16-00.mp4",
      "time_slot": "15:00 \u2013 16:00",
      "url": "https://drive.google.com/file/d/17tPvnejIiELt-baysd1CyVBbi4QfoXdW/view",
      "count_mode": "outbound",
      "line": [
        [
          0.025,
          0.72
        ],
        [
          0.555,
          0.895
        ]
      ],
      "inbound": "up",
      "line_source": "C9 / C14_Lens2 3-Arm O-D Gates (Outbound/Internal)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.195,
              0.315
            ],
            [
              0.735,
              0.355
            ]
          ],
          "label": "Sir Ratnajothi Mw west (LK034)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.755,
              0.375
            ],
            [
              0.655,
              0.685
            ]
          ],
          "label": "St Paul's Mw (LK055)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.025,
              0.72
            ],
            [
              0.555,
              0.895
            ]
          ],
          "label": "Sir Ratnajothi Mw east (LK056)"
        }
      ]
    },
    {
      "id": "day4_c14_lens2_20261219_16_17",
      "dataset": "day4",
      "gpu_shard": "day4_rtx4090",
      "place_code": "C9",
      "place_name": "Sir Ratnajothi Saravanamuttu Mawatha / St Paul's Mawatha (also S6)",
      "camera_id": "C14",
      "lens": "Lens2",
      "date": "2026-12-19",
      "name": "C14_Lens2_2026-12-19_16-00_to_17-00.mp4",
      "time_slot": "16:00 \u2013 17:00",
      "url": "https://drive.google.com/file/d/15wN9Qk3tL4ogAWj7oreNIM9pzFRLeQcB/view",
      "count_mode": "outbound",
      "line": [
        [
          0.025,
          0.72
        ],
        [
          0.555,
          0.895
        ]
      ],
      "inbound": "up",
      "line_source": "C9 / C14_Lens2 3-Arm O-D Gates (Outbound/Internal)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.195,
              0.315
            ],
            [
              0.735,
              0.355
            ]
          ],
          "label": "Sir Ratnajothi Mw west (LK034)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.755,
              0.375
            ],
            [
              0.655,
              0.685
            ]
          ],
          "label": "St Paul's Mw (LK055)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.025,
              0.72
            ],
            [
              0.555,
              0.895
            ]
          ],
          "label": "Sir Ratnajothi Mw east (LK056)"
        }
      ]
    },
    {
      "id": "day4_c14_lens2_20261219_17_18",
      "dataset": "day4",
      "gpu_shard": "day4_rtx4090",
      "place_code": "C9",
      "place_name": "Sir Ratnajothi Saravanamuttu Mawatha / St Paul's Mawatha (also S6)",
      "camera_id": "C14",
      "lens": "Lens2",
      "date": "2026-12-19",
      "name": "C14_Lens2_2026-12-19_17-00_to_18-00.mp4",
      "time_slot": "17:00 \u2013 18:00",
      "url": "https://drive.google.com/file/d/1gN9gQF82KZcohKxRARaQdymlnI1-lHBE/view",
      "count_mode": "outbound",
      "line": [
        [
          0.025,
          0.72
        ],
        [
          0.555,
          0.895
        ]
      ],
      "inbound": "up",
      "line_source": "C9 / C14_Lens2 3-Arm O-D Gates (Outbound/Internal)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.195,
              0.315
            ],
            [
              0.735,
              0.355
            ]
          ],
          "label": "Sir Ratnajothi Mw west (LK034)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.755,
              0.375
            ],
            [
              0.655,
              0.685
            ]
          ],
          "label": "St Paul's Mw (LK055)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.025,
              0.72
            ],
            [
              0.555,
              0.895
            ]
          ],
          "label": "Sir Ratnajothi Mw east (LK056)"
        }
      ]
    },
    {
      "id": "day4_c14_lens2_20261219_18_19",
      "dataset": "day4",
      "gpu_shard": "day4_rtx4090",
      "place_code": "C9",
      "place_name": "Sir Ratnajothi Saravanamuttu Mawatha / St Paul's Mawatha (also S6)",
      "camera_id": "C14",
      "lens": "Lens2",
      "date": "2026-12-19",
      "name": "C14_Lens2_2026-12-19_18-00_to_19-00.mp4",
      "time_slot": "18:00 \u2013 19:00",
      "url": "https://drive.google.com/file/d/1QnNvyvkfuFILGuM1yqjym0Gh-9p67NNf/view",
      "count_mode": "outbound",
      "line": [
        [
          0.025,
          0.72
        ],
        [
          0.555,
          0.895
        ]
      ],
      "inbound": "up",
      "line_source": "C9 / C14_Lens2 3-Arm O-D Gates (Outbound/Internal)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.195,
              0.315
            ],
            [
              0.735,
              0.355
            ]
          ],
          "label": "Sir Ratnajothi Mw west (LK034)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.755,
              0.375
            ],
            [
              0.655,
              0.685
            ]
          ],
          "label": "St Paul's Mw (LK055)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.025,
              0.72
            ],
            [
              0.555,
              0.895
            ]
          ],
          "label": "Sir Ratnajothi Mw east (LK056)"
        }
      ]
    },
    {
      "id": "day4_c18_lens2_20261219_07_08",
      "dataset": "day4",
      "gpu_shard": "day4_rtx4090",
      "place_code": "C11",
      "place_name": "Sea Street / St Paul's Mawatha",
      "camera_id": "C18",
      "lens": "Lens2",
      "date": "2026-12-19",
      "name": "C18_Lens2_2026-12-19_07-00_to_08-00.mp4",
      "time_slot": "07:00 \u2013 08:00",
      "url": "https://drive.google.com/file/d/1bcL8qtfOhbWFNpnFFxkSBaGF1zsPiZDj/view",
      "count_mode": "outbound",
      "line": [
        [
          0.018,
          0.555
        ],
        [
          0.302,
          0.382
        ]
      ],
      "inbound": "down",
      "line_source": "C11 / C18_Lens2 (Dec 19) 3-Arm O-D Gates (Outbound/Internal)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.145,
              0.74
            ],
            [
              0.83,
              0.585
            ]
          ],
          "label": "Sea St south (LK066)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.018,
              0.555
            ],
            [
              0.302,
              0.382
            ]
          ],
          "label": "Sea St north (LK069)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.322,
              0.378
            ],
            [
              0.785,
              0.54
            ]
          ],
          "label": "St Paul's Mw (LK067)"
        }
      ]
    },
    {
      "id": "day4_c18_lens2_20261219_08_09",
      "dataset": "day4",
      "gpu_shard": "day4_rtx4090",
      "place_code": "C11",
      "place_name": "Sea Street / St Paul's Mawatha",
      "camera_id": "C18",
      "lens": "Lens2",
      "date": "2026-12-19",
      "name": "C18_Lens2_2026-12-19_08-00_to_09-00.mp4",
      "time_slot": "08:00 \u2013 09:00",
      "url": "https://drive.google.com/file/d/1hjDtzd2sjYJb45ZytmvVzLbXq5KeZfTS/view",
      "count_mode": "outbound",
      "line": [
        [
          0.018,
          0.555
        ],
        [
          0.302,
          0.382
        ]
      ],
      "inbound": "down",
      "line_source": "C11 / C18_Lens2 (Dec 19) 3-Arm O-D Gates (Outbound/Internal)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.145,
              0.74
            ],
            [
              0.83,
              0.585
            ]
          ],
          "label": "Sea St south (LK066)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.018,
              0.555
            ],
            [
              0.302,
              0.382
            ]
          ],
          "label": "Sea St north (LK069)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.322,
              0.378
            ],
            [
              0.785,
              0.54
            ]
          ],
          "label": "St Paul's Mw (LK067)"
        }
      ]
    },
    {
      "id": "day4_c18_lens2_20261219_09_10",
      "dataset": "day4",
      "gpu_shard": "day4_rtx4090",
      "place_code": "C11",
      "place_name": "Sea Street / St Paul's Mawatha",
      "camera_id": "C18",
      "lens": "Lens2",
      "date": "2026-12-19",
      "name": "C18_Lens2_2026-12-19_09-00_to_10-00.mp4",
      "time_slot": "09:00 \u2013 10:00",
      "url": "https://drive.google.com/file/d/1S9r86-s1XdLitXdpNO8U7DA8fF1B40-2/view",
      "count_mode": "outbound",
      "line": [
        [
          0.018,
          0.555
        ],
        [
          0.302,
          0.382
        ]
      ],
      "inbound": "down",
      "line_source": "C11 / C18_Lens2 (Dec 19) 3-Arm O-D Gates (Outbound/Internal)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.145,
              0.74
            ],
            [
              0.83,
              0.585
            ]
          ],
          "label": "Sea St south (LK066)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.018,
              0.555
            ],
            [
              0.302,
              0.382
            ]
          ],
          "label": "Sea St north (LK069)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.322,
              0.378
            ],
            [
              0.785,
              0.54
            ]
          ],
          "label": "St Paul's Mw (LK067)"
        }
      ]
    },
    {
      "id": "day4_c18_lens2_20261219_10_11",
      "dataset": "day4",
      "gpu_shard": "day4_rtx4090",
      "place_code": "C11",
      "place_name": "Sea Street / St Paul's Mawatha",
      "camera_id": "C18",
      "lens": "Lens2",
      "date": "2026-12-19",
      "name": "C18_Lens2_2026-12-19_10-00_to_11-00.mp4",
      "time_slot": "10:00 \u2013 11:00",
      "url": "https://drive.google.com/file/d/1PgGffnj5SORtl9mC-83P4mlzQMD15NlZ/view",
      "count_mode": "outbound",
      "line": [
        [
          0.018,
          0.555
        ],
        [
          0.302,
          0.382
        ]
      ],
      "inbound": "down",
      "line_source": "C11 / C18_Lens2 (Dec 19) 3-Arm O-D Gates (Outbound/Internal)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.145,
              0.74
            ],
            [
              0.83,
              0.585
            ]
          ],
          "label": "Sea St south (LK066)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.018,
              0.555
            ],
            [
              0.302,
              0.382
            ]
          ],
          "label": "Sea St north (LK069)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.322,
              0.378
            ],
            [
              0.785,
              0.54
            ]
          ],
          "label": "St Paul's Mw (LK067)"
        }
      ]
    },
    {
      "id": "day4_c18_lens2_20261219_11_12",
      "dataset": "day4",
      "gpu_shard": "day4_rtx4090",
      "place_code": "C11",
      "place_name": "Sea Street / St Paul's Mawatha",
      "camera_id": "C18",
      "lens": "Lens2",
      "date": "2026-12-19",
      "name": "C18_Lens2_2026-12-19_11-00_to_12-00.mp4",
      "time_slot": "11:00 \u2013 12:00",
      "url": "https://drive.google.com/file/d/1BoCsFOIfD038fyDDp48QlRX2VbvjjsTv/view",
      "count_mode": "outbound",
      "line": [
        [
          0.018,
          0.555
        ],
        [
          0.302,
          0.382
        ]
      ],
      "inbound": "down",
      "line_source": "C11 / C18_Lens2 (Dec 19) 3-Arm O-D Gates (Outbound/Internal)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.145,
              0.74
            ],
            [
              0.83,
              0.585
            ]
          ],
          "label": "Sea St south (LK066)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.018,
              0.555
            ],
            [
              0.302,
              0.382
            ]
          ],
          "label": "Sea St north (LK069)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.322,
              0.378
            ],
            [
              0.785,
              0.54
            ]
          ],
          "label": "St Paul's Mw (LK067)"
        }
      ]
    },
    {
      "id": "day4_c18_lens2_20261219_12_13",
      "dataset": "day4",
      "gpu_shard": "day4_rtx4090",
      "place_code": "C11",
      "place_name": "Sea Street / St Paul's Mawatha",
      "camera_id": "C18",
      "lens": "Lens2",
      "date": "2026-12-19",
      "name": "C18_Lens2_2026-12-19_12-00_to_13-00.mp4",
      "time_slot": "12:00 \u2013 13:00",
      "url": "https://drive.google.com/file/d/1mRe0Vgpnr-GrbDpkKs_yCGmjyFPLSBUB/view",
      "count_mode": "outbound",
      "line": [
        [
          0.018,
          0.555
        ],
        [
          0.302,
          0.382
        ]
      ],
      "inbound": "down",
      "line_source": "C11 / C18_Lens2 (Dec 19) 3-Arm O-D Gates (Outbound/Internal)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.145,
              0.74
            ],
            [
              0.83,
              0.585
            ]
          ],
          "label": "Sea St south (LK066)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.018,
              0.555
            ],
            [
              0.302,
              0.382
            ]
          ],
          "label": "Sea St north (LK069)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.322,
              0.378
            ],
            [
              0.785,
              0.54
            ]
          ],
          "label": "St Paul's Mw (LK067)"
        }
      ]
    },
    {
      "id": "day4_c18_lens2_20261219_13_14",
      "dataset": "day4",
      "gpu_shard": "day4_rtx4090",
      "place_code": "C11",
      "place_name": "Sea Street / St Paul's Mawatha",
      "camera_id": "C18",
      "lens": "Lens2",
      "date": "2026-12-19",
      "name": "C18_Lens2_2026-12-19_13-00_to_14-00.mp4",
      "time_slot": "13:00 \u2013 14:00",
      "url": "https://drive.google.com/file/d/1jieHveUytcUBF7RB_Q9RIhqWLUgnVt-V/view",
      "count_mode": "outbound",
      "line": [
        [
          0.018,
          0.555
        ],
        [
          0.302,
          0.382
        ]
      ],
      "inbound": "down",
      "line_source": "C11 / C18_Lens2 (Dec 19) 3-Arm O-D Gates (Outbound/Internal)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.145,
              0.74
            ],
            [
              0.83,
              0.585
            ]
          ],
          "label": "Sea St south (LK066)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.018,
              0.555
            ],
            [
              0.302,
              0.382
            ]
          ],
          "label": "Sea St north (LK069)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.322,
              0.378
            ],
            [
              0.785,
              0.54
            ]
          ],
          "label": "St Paul's Mw (LK067)"
        }
      ]
    },
    {
      "id": "day4_c18_lens2_20261219_14_15",
      "dataset": "day4",
      "gpu_shard": "day4_rtx4090",
      "place_code": "C11",
      "place_name": "Sea Street / St Paul's Mawatha",
      "camera_id": "C18",
      "lens": "Lens2",
      "date": "2026-12-19",
      "name": "C18_Lens2_2026-12-19_14-00_to_15-00.mp4",
      "time_slot": "14:00 \u2013 15:00",
      "url": "https://drive.google.com/file/d/1t3XdfSbMa2NcO7aCYCWhLagTqc4Mz5cU/view",
      "count_mode": "outbound",
      "line": [
        [
          0.018,
          0.555
        ],
        [
          0.302,
          0.382
        ]
      ],
      "inbound": "down",
      "line_source": "C11 / C18_Lens2 (Dec 19) 3-Arm O-D Gates (Outbound/Internal)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.145,
              0.74
            ],
            [
              0.83,
              0.585
            ]
          ],
          "label": "Sea St south (LK066)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.018,
              0.555
            ],
            [
              0.302,
              0.382
            ]
          ],
          "label": "Sea St north (LK069)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.322,
              0.378
            ],
            [
              0.785,
              0.54
            ]
          ],
          "label": "St Paul's Mw (LK067)"
        }
      ]
    },
    {
      "id": "day4_c18_lens2_20261219_15_16",
      "dataset": "day4",
      "gpu_shard": "day4_rtx4090",
      "place_code": "C11",
      "place_name": "Sea Street / St Paul's Mawatha",
      "camera_id": "C18",
      "lens": "Lens2",
      "date": "2026-12-19",
      "name": "C18_Lens2_2026-12-19_15-00_to_16-00.mp4",
      "time_slot": "15:00 \u2013 16:00",
      "url": "https://drive.google.com/file/d/1iNFD68KImEuyZ90xPh3y4BrbzKi7G-Z9/view",
      "count_mode": "outbound",
      "line": [
        [
          0.018,
          0.555
        ],
        [
          0.302,
          0.382
        ]
      ],
      "inbound": "down",
      "line_source": "C11 / C18_Lens2 (Dec 19) 3-Arm O-D Gates (Outbound/Internal)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.145,
              0.74
            ],
            [
              0.83,
              0.585
            ]
          ],
          "label": "Sea St south (LK066)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.018,
              0.555
            ],
            [
              0.302,
              0.382
            ]
          ],
          "label": "Sea St north (LK069)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.322,
              0.378
            ],
            [
              0.785,
              0.54
            ]
          ],
          "label": "St Paul's Mw (LK067)"
        }
      ]
    },
    {
      "id": "day4_c18_lens2_20261219_16_17",
      "dataset": "day4",
      "gpu_shard": "day4_rtx4090",
      "place_code": "C11",
      "place_name": "Sea Street / St Paul's Mawatha",
      "camera_id": "C18",
      "lens": "Lens2",
      "date": "2026-12-19",
      "name": "C18_Lens2_2026-12-19_16-00_to_17-00.mp4",
      "time_slot": "16:00 \u2013 17:00",
      "url": "https://drive.google.com/file/d/1Q8SOdpA6cwy6McJS8m22--Nflcl-VFe1/view",
      "count_mode": "outbound",
      "line": [
        [
          0.018,
          0.555
        ],
        [
          0.302,
          0.382
        ]
      ],
      "inbound": "down",
      "line_source": "C11 / C18_Lens2 (Dec 19) 3-Arm O-D Gates (Outbound/Internal)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.145,
              0.74
            ],
            [
              0.83,
              0.585
            ]
          ],
          "label": "Sea St south (LK066)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.018,
              0.555
            ],
            [
              0.302,
              0.382
            ]
          ],
          "label": "Sea St north (LK069)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.322,
              0.378
            ],
            [
              0.785,
              0.54
            ]
          ],
          "label": "St Paul's Mw (LK067)"
        }
      ]
    },
    {
      "id": "day4_c18_lens2_20261219_17_18",
      "dataset": "day4",
      "gpu_shard": "day4_rtx4090",
      "place_code": "C11",
      "place_name": "Sea Street / St Paul's Mawatha",
      "camera_id": "C18",
      "lens": "Lens2",
      "date": "2026-12-19",
      "name": "C18_Lens2_2026-12-19_17-00_to_18-00.mp4",
      "time_slot": "17:00 \u2013 18:00",
      "url": "https://drive.google.com/file/d/1a7VNCuDkiOIFLBQGezrhsfySEKZcQM80/view",
      "count_mode": "outbound",
      "line": [
        [
          0.018,
          0.555
        ],
        [
          0.302,
          0.382
        ]
      ],
      "inbound": "down",
      "line_source": "C11 / C18_Lens2 (Dec 19) 3-Arm O-D Gates (Outbound/Internal)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.145,
              0.74
            ],
            [
              0.83,
              0.585
            ]
          ],
          "label": "Sea St south (LK066)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.018,
              0.555
            ],
            [
              0.302,
              0.382
            ]
          ],
          "label": "Sea St north (LK069)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.322,
              0.378
            ],
            [
              0.785,
              0.54
            ]
          ],
          "label": "St Paul's Mw (LK067)"
        }
      ]
    },
    {
      "id": "day4_c18_lens2_20261219_18_19",
      "dataset": "day4",
      "gpu_shard": "day4_rtx4090",
      "place_code": "C11",
      "place_name": "Sea Street / St Paul's Mawatha",
      "camera_id": "C18",
      "lens": "Lens2",
      "date": "2026-12-19",
      "name": "C18_Lens2_2026-12-19_18-00_to_19-00.mp4",
      "time_slot": "18:00 \u2013 19:00",
      "url": "https://drive.google.com/file/d/1GRkOemksFp_XvAapZMwFQohv_mAY3uiK/view",
      "count_mode": "outbound",
      "line": [
        [
          0.018,
          0.555
        ],
        [
          0.302,
          0.382
        ]
      ],
      "inbound": "down",
      "line_source": "C11 / C18_Lens2 (Dec 19) 3-Arm O-D Gates (Outbound/Internal)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.145,
              0.74
            ],
            [
              0.83,
              0.585
            ]
          ],
          "label": "Sea St south (LK066)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.018,
              0.555
            ],
            [
              0.302,
              0.382
            ]
          ],
          "label": "Sea St north (LK069)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.322,
              0.378
            ],
            [
              0.785,
              0.54
            ]
          ],
          "label": "St Paul's Mw (LK067)"
        }
      ]
    },
    {
      "id": "day4_c16_lens1_20261219_07_08",
      "dataset": "day4",
      "gpu_shard": "day4_rtx4090",
      "place_code": "C3",
      "place_name": "Bastian Mawatha / Olcott Mawatha",
      "camera_id": "C16",
      "lens": "Lens1",
      "date": "2026-12-19",
      "name": "C16_Lens1_2026-12-19_07-00_to_08-00.mp4",
      "time_slot": "07:00 \u2013 08:00",
      "url": "https://drive.google.com/file/d/1FTZ7vNUeqGNkDDvnn6LD6zbvodaIeLVj/view",
      "count_mode": "both",
      "line": [
        [
          0.24,
          0.395
        ],
        [
          0.555,
          0.365
        ]
      ],
      "inbound": "down",
      "line_source": "C3 / C16_Lens1 4-Arm O-D Gates (Inbound/Internal + U-turns)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.215,
              0.418
            ],
            [
              0.235,
              0.725
            ]
          ],
          "label": "Olcott Mw east (LK027)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.24,
              0.395
            ],
            [
              0.555,
              0.365
            ]
          ],
          "label": "W. E. Bastian Mw (LK045)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.575,
              0.375
            ],
            [
              0.805,
              0.895
            ]
          ],
          "label": "Fort Railway Stn Rd"
        },
        {
          "arm": "D",
          "line": [
            [
              0.31,
              0.92
            ],
            [
              0.785,
              0.92
            ]
          ],
          "label": "Olcott Mw west (LK044)"
        }
      ]
    },
    {
      "id": "day4_c16_lens1_20261219_08_09",
      "dataset": "day4",
      "gpu_shard": "day4_rtx4090",
      "place_code": "C3",
      "place_name": "Bastian Mawatha / Olcott Mawatha",
      "camera_id": "C16",
      "lens": "Lens1",
      "date": "2026-12-19",
      "name": "C16_Lens1_2026-12-19_08-00_to_09-00.mp4",
      "time_slot": "08:00 \u2013 09:00",
      "url": "https://drive.google.com/file/d/1HXcA0EezTVZVw9YTFl9XljHiwOXAvNhU/view",
      "count_mode": "both",
      "line": [
        [
          0.24,
          0.395
        ],
        [
          0.555,
          0.365
        ]
      ],
      "inbound": "down",
      "line_source": "C3 / C16_Lens1 4-Arm O-D Gates (Inbound/Internal + U-turns)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.215,
              0.418
            ],
            [
              0.235,
              0.725
            ]
          ],
          "label": "Olcott Mw east (LK027)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.24,
              0.395
            ],
            [
              0.555,
              0.365
            ]
          ],
          "label": "W. E. Bastian Mw (LK045)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.575,
              0.375
            ],
            [
              0.805,
              0.895
            ]
          ],
          "label": "Fort Railway Stn Rd"
        },
        {
          "arm": "D",
          "line": [
            [
              0.31,
              0.92
            ],
            [
              0.785,
              0.92
            ]
          ],
          "label": "Olcott Mw west (LK044)"
        }
      ]
    },
    {
      "id": "day4_c16_lens1_20261219_09_10",
      "dataset": "day4",
      "gpu_shard": "day4_rtx4090",
      "place_code": "C3",
      "place_name": "Bastian Mawatha / Olcott Mawatha",
      "camera_id": "C16",
      "lens": "Lens1",
      "date": "2026-12-19",
      "name": "C16_Lens1_2026-12-19_09-00_to_10-00.mp4",
      "time_slot": "09:00 \u2013 10:00",
      "url": "https://drive.google.com/file/d/11w2Rr6hlaOLM8C1ckoJxCx7uPOgkq9zp/view",
      "count_mode": "both",
      "line": [
        [
          0.24,
          0.395
        ],
        [
          0.555,
          0.365
        ]
      ],
      "inbound": "down",
      "line_source": "C3 / C16_Lens1 4-Arm O-D Gates (Inbound/Internal + U-turns)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.215,
              0.418
            ],
            [
              0.235,
              0.725
            ]
          ],
          "label": "Olcott Mw east (LK027)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.24,
              0.395
            ],
            [
              0.555,
              0.365
            ]
          ],
          "label": "W. E. Bastian Mw (LK045)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.575,
              0.375
            ],
            [
              0.805,
              0.895
            ]
          ],
          "label": "Fort Railway Stn Rd"
        },
        {
          "arm": "D",
          "line": [
            [
              0.31,
              0.92
            ],
            [
              0.785,
              0.92
            ]
          ],
          "label": "Olcott Mw west (LK044)"
        }
      ]
    },
    {
      "id": "day4_c16_lens1_20261219_10_11",
      "dataset": "day4",
      "gpu_shard": "day4_rtx4090",
      "place_code": "C3",
      "place_name": "Bastian Mawatha / Olcott Mawatha",
      "camera_id": "C16",
      "lens": "Lens1",
      "date": "2026-12-19",
      "name": "C16_Lens1_2026-12-19_10-00_to_11-00.mp4",
      "time_slot": "10:00 \u2013 11:00",
      "url": "https://drive.google.com/file/d/1aGGY-1dzp9WhRlI--AkPWNDKQKa-7fjy/view",
      "count_mode": "both",
      "line": [
        [
          0.24,
          0.395
        ],
        [
          0.555,
          0.365
        ]
      ],
      "inbound": "down",
      "line_source": "C3 / C16_Lens1 4-Arm O-D Gates (Inbound/Internal + U-turns)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.215,
              0.418
            ],
            [
              0.235,
              0.725
            ]
          ],
          "label": "Olcott Mw east (LK027)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.24,
              0.395
            ],
            [
              0.555,
              0.365
            ]
          ],
          "label": "W. E. Bastian Mw (LK045)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.575,
              0.375
            ],
            [
              0.805,
              0.895
            ]
          ],
          "label": "Fort Railway Stn Rd"
        },
        {
          "arm": "D",
          "line": [
            [
              0.31,
              0.92
            ],
            [
              0.785,
              0.92
            ]
          ],
          "label": "Olcott Mw west (LK044)"
        }
      ]
    },
    {
      "id": "day4_c16_lens1_20261219_11_12",
      "dataset": "day4",
      "gpu_shard": "day4_rtx4090",
      "place_code": "C3",
      "place_name": "Bastian Mawatha / Olcott Mawatha",
      "camera_id": "C16",
      "lens": "Lens1",
      "date": "2026-12-19",
      "name": "C16_Lens1_2026-12-19_11-00_to_12-00.mp4",
      "time_slot": "11:00 \u2013 12:00",
      "url": "https://drive.google.com/file/d/1bOCmiBRxybg8E8QEH-3tNCXwdLj-lAjH/view",
      "count_mode": "both",
      "line": [
        [
          0.24,
          0.395
        ],
        [
          0.555,
          0.365
        ]
      ],
      "inbound": "down",
      "line_source": "C3 / C16_Lens1 4-Arm O-D Gates (Inbound/Internal + U-turns)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.215,
              0.418
            ],
            [
              0.235,
              0.725
            ]
          ],
          "label": "Olcott Mw east (LK027)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.24,
              0.395
            ],
            [
              0.555,
              0.365
            ]
          ],
          "label": "W. E. Bastian Mw (LK045)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.575,
              0.375
            ],
            [
              0.805,
              0.895
            ]
          ],
          "label": "Fort Railway Stn Rd"
        },
        {
          "arm": "D",
          "line": [
            [
              0.31,
              0.92
            ],
            [
              0.785,
              0.92
            ]
          ],
          "label": "Olcott Mw west (LK044)"
        }
      ]
    },
    {
      "id": "day4_c16_lens1_20261219_12_13",
      "dataset": "day4",
      "gpu_shard": "day4_rtx4090",
      "place_code": "C3",
      "place_name": "Bastian Mawatha / Olcott Mawatha",
      "camera_id": "C16",
      "lens": "Lens1",
      "date": "2026-12-19",
      "name": "C16_Lens1_2026-12-19_12-00_to_13-00.mp4",
      "time_slot": "12:00 \u2013 13:00",
      "url": "https://drive.google.com/file/d/1lEOXriuV34zWuFn1PBUwIRe6quB3exbd/view",
      "count_mode": "both",
      "line": [
        [
          0.24,
          0.395
        ],
        [
          0.555,
          0.365
        ]
      ],
      "inbound": "down",
      "line_source": "C3 / C16_Lens1 4-Arm O-D Gates (Inbound/Internal + U-turns)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.215,
              0.418
            ],
            [
              0.235,
              0.725
            ]
          ],
          "label": "Olcott Mw east (LK027)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.24,
              0.395
            ],
            [
              0.555,
              0.365
            ]
          ],
          "label": "W. E. Bastian Mw (LK045)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.575,
              0.375
            ],
            [
              0.805,
              0.895
            ]
          ],
          "label": "Fort Railway Stn Rd"
        },
        {
          "arm": "D",
          "line": [
            [
              0.31,
              0.92
            ],
            [
              0.785,
              0.92
            ]
          ],
          "label": "Olcott Mw west (LK044)"
        }
      ]
    },
    {
      "id": "day4_c16_lens1_20261219_13_14",
      "dataset": "day4",
      "gpu_shard": "day4_rtx4090",
      "place_code": "C3",
      "place_name": "Bastian Mawatha / Olcott Mawatha",
      "camera_id": "C16",
      "lens": "Lens1",
      "date": "2026-12-19",
      "name": "C16_Lens1_2026-12-19_13-00_to_14-00.mp4",
      "time_slot": "13:00 \u2013 14:00",
      "url": "https://drive.google.com/file/d/1o4oPoyX0PcWZJKiVkU6lGLfmyFXrx_hZ/view",
      "count_mode": "both",
      "line": [
        [
          0.24,
          0.395
        ],
        [
          0.555,
          0.365
        ]
      ],
      "inbound": "down",
      "line_source": "C3 / C16_Lens1 4-Arm O-D Gates (Inbound/Internal + U-turns)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.215,
              0.418
            ],
            [
              0.235,
              0.725
            ]
          ],
          "label": "Olcott Mw east (LK027)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.24,
              0.395
            ],
            [
              0.555,
              0.365
            ]
          ],
          "label": "W. E. Bastian Mw (LK045)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.575,
              0.375
            ],
            [
              0.805,
              0.895
            ]
          ],
          "label": "Fort Railway Stn Rd"
        },
        {
          "arm": "D",
          "line": [
            [
              0.31,
              0.92
            ],
            [
              0.785,
              0.92
            ]
          ],
          "label": "Olcott Mw west (LK044)"
        }
      ]
    },
    {
      "id": "day4_c16_lens1_20261219_14_15",
      "dataset": "day4",
      "gpu_shard": "day4_rtx4090",
      "place_code": "C3",
      "place_name": "Bastian Mawatha / Olcott Mawatha",
      "camera_id": "C16",
      "lens": "Lens1",
      "date": "2026-12-19",
      "name": "C16_Lens1_2026-12-19_14-00_to_15-00.mp4",
      "time_slot": "14:00 \u2013 15:00",
      "url": "https://drive.google.com/file/d/1fZPb1LN-WKDi520eIZDYDmiP8xRxjvfi/view",
      "count_mode": "both",
      "line": [
        [
          0.24,
          0.395
        ],
        [
          0.555,
          0.365
        ]
      ],
      "inbound": "down",
      "line_source": "C3 / C16_Lens1 4-Arm O-D Gates (Inbound/Internal + U-turns)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.215,
              0.418
            ],
            [
              0.235,
              0.725
            ]
          ],
          "label": "Olcott Mw east (LK027)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.24,
              0.395
            ],
            [
              0.555,
              0.365
            ]
          ],
          "label": "W. E. Bastian Mw (LK045)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.575,
              0.375
            ],
            [
              0.805,
              0.895
            ]
          ],
          "label": "Fort Railway Stn Rd"
        },
        {
          "arm": "D",
          "line": [
            [
              0.31,
              0.92
            ],
            [
              0.785,
              0.92
            ]
          ],
          "label": "Olcott Mw west (LK044)"
        }
      ]
    },
    {
      "id": "day4_c16_lens1_20261219_15_16",
      "dataset": "day4",
      "gpu_shard": "day4_rtx4090",
      "place_code": "C3",
      "place_name": "Bastian Mawatha / Olcott Mawatha",
      "camera_id": "C16",
      "lens": "Lens1",
      "date": "2026-12-19",
      "name": "C16_Lens1_2026-12-19_15-00_to_16-00.mp4",
      "time_slot": "15:00 \u2013 16:00",
      "url": "https://drive.google.com/file/d/1Fwn_t_eON_6T025ZlW9yZxxV1KWYatw2/view",
      "count_mode": "both",
      "line": [
        [
          0.24,
          0.395
        ],
        [
          0.555,
          0.365
        ]
      ],
      "inbound": "down",
      "line_source": "C3 / C16_Lens1 4-Arm O-D Gates (Inbound/Internal + U-turns)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.215,
              0.418
            ],
            [
              0.235,
              0.725
            ]
          ],
          "label": "Olcott Mw east (LK027)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.24,
              0.395
            ],
            [
              0.555,
              0.365
            ]
          ],
          "label": "W. E. Bastian Mw (LK045)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.575,
              0.375
            ],
            [
              0.805,
              0.895
            ]
          ],
          "label": "Fort Railway Stn Rd"
        },
        {
          "arm": "D",
          "line": [
            [
              0.31,
              0.92
            ],
            [
              0.785,
              0.92
            ]
          ],
          "label": "Olcott Mw west (LK044)"
        }
      ]
    },
    {
      "id": "day4_c16_lens1_20261219_16_17",
      "dataset": "day4",
      "gpu_shard": "day4_rtx4090",
      "place_code": "C3",
      "place_name": "Bastian Mawatha / Olcott Mawatha",
      "camera_id": "C16",
      "lens": "Lens1",
      "date": "2026-12-19",
      "name": "C16_Lens1_2026-12-19_16-00_to_17-00.mp4",
      "time_slot": "16:00 \u2013 17:00",
      "url": "https://drive.google.com/file/d/14wW2v7ZGIskZdNgaaQFEQfGmMAz-PSPh/view",
      "count_mode": "both",
      "line": [
        [
          0.24,
          0.395
        ],
        [
          0.555,
          0.365
        ]
      ],
      "inbound": "down",
      "line_source": "C3 / C16_Lens1 4-Arm O-D Gates (Inbound/Internal + U-turns)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.215,
              0.418
            ],
            [
              0.235,
              0.725
            ]
          ],
          "label": "Olcott Mw east (LK027)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.24,
              0.395
            ],
            [
              0.555,
              0.365
            ]
          ],
          "label": "W. E. Bastian Mw (LK045)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.575,
              0.375
            ],
            [
              0.805,
              0.895
            ]
          ],
          "label": "Fort Railway Stn Rd"
        },
        {
          "arm": "D",
          "line": [
            [
              0.31,
              0.92
            ],
            [
              0.785,
              0.92
            ]
          ],
          "label": "Olcott Mw west (LK044)"
        }
      ]
    },
    {
      "id": "day4_c16_lens1_20261219_17_18",
      "dataset": "day4",
      "gpu_shard": "day4_rtx4090",
      "place_code": "C3",
      "place_name": "Bastian Mawatha / Olcott Mawatha",
      "camera_id": "C16",
      "lens": "Lens1",
      "date": "2026-12-19",
      "name": "C16_Lens1_2026-12-19_17-00_to_18-00.mp4",
      "time_slot": "17:00 \u2013 18:00",
      "url": "https://drive.google.com/file/d/1hSNjP3vQAw-XnU2WrjwJHNr-blzW9_Rx/view",
      "count_mode": "both",
      "line": [
        [
          0.24,
          0.395
        ],
        [
          0.555,
          0.365
        ]
      ],
      "inbound": "down",
      "line_source": "C3 / C16_Lens1 4-Arm O-D Gates (Inbound/Internal + U-turns)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.215,
              0.418
            ],
            [
              0.235,
              0.725
            ]
          ],
          "label": "Olcott Mw east (LK027)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.24,
              0.395
            ],
            [
              0.555,
              0.365
            ]
          ],
          "label": "W. E. Bastian Mw (LK045)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.575,
              0.375
            ],
            [
              0.805,
              0.895
            ]
          ],
          "label": "Fort Railway Stn Rd"
        },
        {
          "arm": "D",
          "line": [
            [
              0.31,
              0.92
            ],
            [
              0.785,
              0.92
            ]
          ],
          "label": "Olcott Mw west (LK044)"
        }
      ]
    },
    {
      "id": "day4_c16_lens1_20261219_18_19",
      "dataset": "day4",
      "gpu_shard": "day4_rtx4090",
      "place_code": "C3",
      "place_name": "Bastian Mawatha / Olcott Mawatha",
      "camera_id": "C16",
      "lens": "Lens1",
      "date": "2026-12-19",
      "name": "C16_Lens1_2026-12-19_18-00_to_19-00.mp4",
      "time_slot": "18:00 \u2013 19:00",
      "url": "https://drive.google.com/file/d/1Yeb05KgaHGuiexYLk0n9tlE5jU4Xacx6/view",
      "count_mode": "both",
      "line": [
        [
          0.24,
          0.395
        ],
        [
          0.555,
          0.365
        ]
      ],
      "inbound": "down",
      "line_source": "C3 / C16_Lens1 4-Arm O-D Gates (Inbound/Internal + U-turns)",
      "gates": [
        {
          "arm": "A",
          "line": [
            [
              0.215,
              0.418
            ],
            [
              0.235,
              0.725
            ]
          ],
          "label": "Olcott Mw east (LK027)"
        },
        {
          "arm": "B",
          "line": [
            [
              0.24,
              0.395
            ],
            [
              0.555,
              0.365
            ]
          ],
          "label": "W. E. Bastian Mw (LK045)"
        },
        {
          "arm": "C",
          "line": [
            [
              0.575,
              0.375
            ],
            [
              0.805,
              0.895
            ]
          ],
          "label": "Fort Railway Stn Rd"
        },
        {
          "arm": "D",
          "line": [
            [
              0.31,
              0.92
            ],
            [
              0.785,
              0.92
            ]
          ],
          "label": "Olcott Mw west (LK044)"
        }
      ]
    }
  ]
};
