# Materials Discovery workflows

Choose a decision that changes which material an experimentalist would test.
Bundle the evidence, units, provenance and measurement conditions. Give each
candidate a stable identifier that distinguishes polymorphs and processing
conditions where relevant.

The tables below group example decisions by area. They are examples, not a
list to pick from. Other decisions in Materials Discovery are welcome, and a
task close to one of the rows needs its own inputs and its own angle.

## Energy storage

| Decision | Evidence to supply | What the verifier can check |
| --- | --- | --- |
| Shortlist solid electrolytes | Conductivity at several temperatures, phase stability and uncertainty | Compare candidates under the stated operating conditions and accept equivalent rankings within measurement resolution. |
| Pick cathode dopants to synthesize | Computed formation energies, voltage profiles and competing phases | Check that the chosen set is stable against decomposition and stays inside the voltage window. |
| Decide whether a cell chemistry meets a cycle-life target | Capacity fade curves from several cells, test conditions and impedance data | Check the projected life at the stated conditions and accept answers within cell-to-cell scatter. |

## Catalysis and surfaces

| Decision | Evidence to supply | What the verifier can check |
| --- | --- | --- |
| Choose an electrocatalyst for scale-up | Adsorption energies, surface stability under the operating potential and measured activity | Check that the choice is active and survives the stated potential and pH. |
| Identify the active surface termination | Surface energies for candidate terminations, gas-phase conditions and spectroscopy | Check that the chosen termination is the stable one at the stated temperature and pressure. |

## Structural alloys and ceramics

| Decision | Evidence to supply | What the verifier can check |
| --- | --- | --- |
| Select alloy heat treatments | Composition, thermal history and replicate strength and ductility measurements | Check feasibility against the design limits and allow tied Pareto-optimal choices. |
| Set the safe service temperature of an alloy | Creep, oxidation and phase-fraction data | Check that the limit follows from the weakest property, with the stated margin. |
| Choose a coating for a corrosive environment | Corrosion rates, adhesion tests and thermal expansion mismatch | Check that the choice meets every limit together, not the best single property. |

## Electronic, optical and thermoelectric materials

| Decision | Evidence to supply | What the verifier can check |
| --- | --- | --- |
| Prioritize photovoltaic absorbers | Crystal structures, optical spectra and competing phases | Check that the chosen phase meets both optical and stability requirements using consistent units. |
| Select a thermoelectric composition | Seebeck coefficient, electrical and thermal conductivity against temperature and doping | Check the figure of merit over the operating range, not at its peak. |
| Decide whether a dopant gives the carrier type a device needs | Defect formation energies, chemical potential limits and Hall measurements | Check the predicted carrier type and concentration under the stated growth conditions. |

## Polymers and soft materials

| Decision | Evidence to supply | What the verifier can check |
| --- | --- | --- |
| Qualify a polymer electrolyte or membrane | Glass transition, conductivity, mechanical and swelling measurements | Check that all design limits are met together and accept tied candidates. |
| Choose a formulation for a processing window | Rheology at several temperatures and shear rates, thermal stability | Check that the choice stays inside the window at the stated processing conditions. |

## Porous materials and separations

| Decision | Evidence to supply | What the verifier can check |
| --- | --- | --- |
| Rank porous frameworks for CO2 capture from humid flue gas | Isotherms at several temperatures, water uptake and cycling data | Compare working capacity under the stated conditions, not dry single-point uptake. |
| Select a membrane material for a gas pair | Permeability and selectivity data, aging and plasticization measurements | Check performance at the stated pressure and after aging, not the fresh-film value. |

## Characterization and structure

| Decision | Evidence to supply | What the verifier can check |
| --- | --- | --- |
| Assign the phases in a new sample | Diffraction patterns, candidate structures and nominal composition | Accept phase fractions within refinement uncertainty. |
| Decide whether a sample is the intended polymorph | Diffraction, thermal analysis and spectroscopy on the same batch | Check that the call agrees with all three measurements, including any that conflict. |

## Models and simulation

| Decision | Evidence to supply | What the verifier can check |
| --- | --- | --- |
| Accept or reject a machine-learned interatomic potential for a study | Training set, held-out configurations and reference energies and forces | Check the error in the regime the study depends on, such as near a transition state. |
| Decide whether a calculation setup is converged enough to rank candidates | Energies against cutoff, k-point mesh and cell size for several candidates | Check that the ranking is stable under the accepted settings, not only the absolute energies. |

## Synthesis and experiment planning

| Decision | Evidence to supply | What the verifier can check |
| --- | --- | --- |
| Decide whether a predicted compound is worth a synthesis attempt | Energies above the hull, competing polymorphs and precursor reaction energies | Check that the go or no-go call agrees with the stability evidence within its uncertainty. |
| Choose the next experiments in a composition space | Existing noisy measurements and the cost of each experiment | Check that the selected points beat a random and a greedy baseline on held-out data. |

## Adapt a workflow into a Doozer task

1. Choose an area and a practitioner with a concrete decision to make.
2. Select inputs with documented provenance, units, measurement conditions and uncertainty.
3. Define a consequential result, such as a shortlist, a ranking, a go or no-go call, an operating limit or the next experiment.
4. Include the context needed to judge model assumptions and data quality.
5. Specify the required output files, keys, units and acceptance criteria in the [task contract](task/instruction.md).
6. Keep method selection open wherever it is part of the scientific work.
7. Implement the reference workflow from the supplied inputs. Keep reference calculations private.
8. Assess outputs with independent recalculation, physical constraints, held-out performance or feasibility limits.
9. Test plausible alternative methods on the supplied data before deciding how tightly to grade the result.
10. Run the authoring and review steps in the [main guide](README.md).

The scientific dependencies create the difficulty. A competing phase can remove
the top candidate. The measurement temperature can reverse a ranking. A
convergence setting can change which structure is stable. A processing history
can make two samples of the same composition behave differently.

Vary what makes your tasks hard. If several tasks turn on the same skill, for
example the same uncertainty estimate or the same data-cleaning step, they
count as one idea however different the materials are.
