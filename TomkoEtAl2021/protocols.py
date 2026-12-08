import sys
import random
import matplotlib.pyplot as plt
import argparse
import h5py
import numpy as np
from neuron import h,  load_mechanisms
from matplotlib.pyplot import cm

import spines 
gAMPA = 1e-5
AtoN_ratio = 2.1 # at 6-8 weeks  doi: 10.1113/jphysiol.2008.160929

gNMDA = gAMPA/AtoN_ratio

SPINE_COUNTS = [1, 2, 3, 5, 8]
PROTOCOLS = {
    '1EPSP': (1, 10.0),
    '4EPSP_100Hz': (4, 10.0),
    #'100EPSP_100Hz': (100, 10.0),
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
 
    return parser

def run(n_syn, number, interval, branch, spine_density, stim_type):
    cell = spines.TomkoSpines(spine_density=spine_density, dend=[branch])
    
    #pre = {}
    #release = {}
    stims = {}
    net_connections = {}
    
    syns_ampar, syns_nmdar = {}, {}

    for dend in cell.positions.keys():
        stims[dend] = []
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
            stim, netcon = spines.add_stim(ampar, number,
                                           interval, STIM_START, 1)
            stims[dend].append(stim)
            net_connections[dend].append(netcon)
            nmdar = spines.add_synapse_nmda(sec, gNMDA)
            stim, netcon = spines.add_stim(nmdar, number,
                                           interval, STIM_START, 1)
            stims[dend].append(stim)
            net_connections[dend].append(netcon)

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

    h.dt = 0.025
    tstop = STIM_START + number * interval + TAIL
    h.v_init = Vrest
    h.celsius = 35
    h.finitialize(Vrest)
    h.fcurrent()
    h.cvode_active(1)
    h.cvode.atol(1e-6)
    h.continuerun(tstop)
    return t_vec, ica_soma, ica_dend, ica_spine, v_soma, v_spine, flux_per_um, fpu_spine, transmitter, v_dend


def main(branch, spine_density, stim_type, output_name):
    out_path = "%s_%s.h5" % (output_name, stim_type)
    with h5py.File(out_path, 'w') as f:
        for protocol, (number, interval) in PROTOCOLS.items():
            for n_syn in SPINE_COUNTS:
                out = run(n_syn,
                          number,
                          interval, branch, spine_density, stim_type)
                t, ica_soma, ica_dend, ica_spine, v_soma, v_spine, fpu, fpu_spine, trans, v_dend = out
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
    
    main(args.branch, args.spine_density, args.stim_type, args.output)
