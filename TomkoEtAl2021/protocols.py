import sys
import random
import matplotlib.pyplot as plt
import argparse
import h5py
import numpy as np
from neuron import h,  load_mechanisms
from matplotlib.pyplot import cm

import spines 

SPINE_COUNTS = [1, 2, 3, 5, 8]


PROTOCOLS = {
    "TBS_Rangamani": {
        "ISI": 1/50,
        "number": 5,
        "inter_burst": 1/5,
        "n_burst": 5,
        "inter_train": 2000,
        "n_train": 2,
        "STIM_START": 500,
    },
    "1_train_TBS_Rangamani": {
        "ISI": 1/50,
        "number": 5,
        "inter_burst": 1/5,
        "n_burst": 5,
        "inter_train": 2000,
        "n_train": 1,
        "STIM_START": 500,
    },
    "1_EPSP": {
        "ISI": 1/50,
        "number": 1,
        "inter_burst": 1/5,
        "n_burst": 1,
        "inter_train": 2000,
        "n_train": 1,
        "STIM_START": 500,
    },
    "4EPSP_100Hz": {
        "ISI": 1/100,
        "number": 4,
        "inter_burst": 1/5,
        "n_burst": 1,
        "inter_train": 2000,
        "n_train": 1,
        "STIM_START": 500,
    },
    "100EPSP_100Hz": {
        "ISI": 1/100,
        "number": 100,
        "inter_burst": 1/5,
        "n_burst": 1,
        "inter_train": 2000,
        "n_train": 1,
        "STIM_START": 500,
    },
    
}

STIM_START = 500.0
TAIL = 300.0
Vrest = -65

dt = 1


def Parser():
    parser = argparse.ArgumentParser(description='Run spine stimulation')
    parser.add_argument('--stim_type', default="dispersed",
                        help='Specify either dispersed or clustered')
    parser.add_argument('--no_ltype', default=False,
                        help='If l-types will be included')
    parser.add_argument('--branch', default="lm_medium1",
                        help='Specify branch with spines')
    parser.add_argument('--spine_density', default=1.,
                        help='Specify spine density in spines/um')
    parser.add_argument('--output', default="results",
                        help='Specify, where to save results')
    parser.add_argument('--model', default="ctrl",
                        help='What model to run: crtl, aged')
    parser.add_argument('--bath', default=2,
                        help='Ca2+ solution in the bath/extracellular space')
  
    return parser


def prepare_stim(stim_properties):
    spike_times = []
    for train in range(stim_properties["n_train"]):
            for burst in range(stim_properties["n_burst"]):
                for i in range(stim_properties["number"]):
                    spike_times.append(stim_properties["STIM_START"]
                                       +train*stim_properties["inter_train"]
                                       +burst*stim_properties["inter_burst"]
                                       +i*stim_properties["ISI"])
    return spike_times


def run(n_syn, stim_par, branch, spine_density, stim_type, model, bath):
    if model == "aged":
        cell = spines.TomkoOld(spine_density=spine_density, dend=[branch])
        gAMPA = 0.75e-5
        AtoN_ratio = 3
        gNMDA = gAMPA/AtoN_ratio
    else:
        cell = spines.TomkoSpines(spine_density=spine_density, dend=[branch])
        gAMPA = 1e-5
        AtoN_ratio = 2.1 # at 6-8 weeks  doi: 10.1113/jphysiol.2008.160929
        gNMDA = gAMPA/AtoN_ratio
        
    net_connections = {}
    syns_ampar, syns_nmdar = {}, {}
    stim_times = h.Vector(prepare_stim(stim_par))
    stim = h.VecStim()
    stim.play(stim_times)
    for dend in cell.positions.keys():
        net_connections[dend] = []
        if stim_type == "dispersed":
            random.seed(1)
            NSPINES = len(cell.positions[dend])
            random_pos = random.sample(list(range(NSPINES)), n_syn)
        else:
            random_pos = [x+17 for x in range(n_syn)] 
        print(random_pos)
        
        head_list = [cell.positions[dend][x][0][0]
                     for x in cell.positions[dend].keys()]
        targets = [head_list[x] for x in random_pos]
        syns_ampar[dend] = []
        syns_nmdar[dend] = []
       
        
        for sec in targets:
            ampar = spines.add_synapse_ampa(sec, gAMPA)
            nmdar = spines.add_synapse_nmda(sec, gNMDA)                    
            net_connections[dend].append(h.NetCon(stim, ampar))
            net_connections[dend].append(h.NetCon(stim, nmdar))
            syns_ampar[dend] += [ampar]
            syns_nmdar[dend] += [nmdar]

    if args.no_ltype:
        for sec in h.allsec():
            try:
                sec.gbar_cal12 = 0
                sec.gbar_cal13 = 0
            except AttributeError:
                continue

    ica_soma = h.Vector().record(cell.soma[0](0.5)._ref_ica, dt)
    v_soma = h.Vector().record(cell.soma[0](0.5)._ref_v, dt)
    ica_dend = {}
    flux_per_um = {}
    v_dend = {}

    for dend in cell.positions:
        x = cell.find_sec(dend)
        ica_dend[dend] = h.Vector().record(x(0.5)._ref_ica, dt)
        v_dend[dend] = h.Vector().record(x(0.5)._ref_v, dt)
        to_mech = getattr(x(0.5), "cacum")
        flux_per_um[dend] = h.Vector().record(to_mech._ref_flux_per_um, dt)
    ica_spine = {}
    v_spine = {}
    fpu_spine = {}
    transmitter = {}
    for dend in cell.positions.keys():
        ica_spine[dend] = []
        v_spine[dend] = []
        fpu_spine[dend] = []
        for i, x in enumerate(cell.positions[dend].keys()):
            syn_seg = cell.positions[dend][x][0][0]
            ica_spine[dend].append(h.Vector().record(syn_seg(0.5)._ref_ica, dt))
            v_spine[dend].append(h.Vector().record(syn_seg(0.5)._ref_v, dt))
            to_mech = getattr(syn_seg(0.5), "cacum")
            fpu_spine[dend].append(h.Vector().record(to_mech._ref_flux, dt))

        first_stim_spine = list(cell.positions[dend].keys())[random_pos[0]]
        syn_seg = cell.positions[dend][first_stim_spine][0][0]
        transmitter[dend] = h.Vector().record(syn_seg(0.5)._ref_gluti, dt)
    t_vec = h.Vector().record(h._ref_t, dt)
    h.cao0_ca_ion = bath
    h.dt = 0.025
    tstop = TAIL + stim_times[-1]
    h.v_init = Vrest
    h.celsius = 35
    h.finitialize(Vrest)
    h.fcurrent()
    h.cvode_active(1)
    h.cvode.atol(1e-6)
    h.continuerun(tstop)
    return t_vec, ica_soma, ica_dend, ica_spine, v_soma, v_spine, flux_per_um, fpu_spine, transmitter, v_dend


def main(branch, spine_density, stim_type, output_name, model, bath):

    with h5py.File(output_name, 'w') as f:
        for protocol, specification in PROTOCOLS.items():
            for n_syn in SPINE_COUNTS:
                out = run(n_syn, specification, branch, spine_density,
                          stim_type, model, bath)
                (t, ica_soma, ica_dend, ica_spine, v_soma,
                 v_spine, fpu, fpu_spine, trans, v_dend) = out
                grp = f.create_group('%s/%dspines' % (protocol, n_syn))
                grp.create_dataset('t', data=np.array(t))
                grp.create_dataset('ica_soma', data=np.array(ica_soma))
                for dend in ica_dend.keys():
                    grp.create_dataset('ica_dend_%s'%dend,
                                       data=np.array(ica_dend[dend]))
                    grp.create_dataset('v_dend_%s'%dend,
                                       data=np.array(v_dend[dend]))

                    grp.create_dataset('fpu_dend_%s'%dend,
                                       data=np.array(fpu[dend]))
                    grp.create_dataset('transmitter_1st_spine_%s'%dend,
                                       data=np.array(trans[dend]))
                    for i, x in enumerate(ica_spine[dend]):
                        grp.create_dataset('ica_spine_%s_stim_%d' %(dend, i),
                                           data=np.array(x))
                        grp.create_dataset('v_spine_%s_stim_%d' %(dend, i),
                                           data=np.array(v_spine[dend][i]))
                        grp.create_dataset('fpu_spine_%s_stim_%d' %(dend, i),
                                           data=np.array(fpu_spine[dend][i]))
                grp.create_dataset('v_soma', data=np.array(v_soma))
                print(protocol, n_syn, 'done')

   
if __name__ == '__main__':
    args = Parser().parse_args()
    print(args)
    output = "results"
    if args.no_ltype:
        output += "_no_ltype"
    if args.model == "aged":
        output += "_aged"
    else:
        output += "_ctrl"
    output += "Ca_ext_%3.1f.h5" % args.bath 
        
    main(args.branch, args.spine_density, args.stim_type, output, args.model,
         args.bath)
