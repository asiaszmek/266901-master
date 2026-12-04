from builtins import range
import os
import numpy as np
import sciunit
import hippounit.capabilities as cap
from quantities import ms,mV,Hz
from neuron import h, gui, load_mechanisms
from subprocess import run
import multiprocessing
import zipfile
import collections

import collections

import json

import pkg_resources
import sys
import spines



NSPINES = 100



def find_sec(cell, name):
    for sec in cell.all:
        if name in sec.name():
            return sec


def find_go(my_model, trunk_origin):
    dend_loc = []
    try:
        soma = my_model.soma[0]
    except TypeError:
        soma = my_model.soma
    for sec in my_model.oblique_sec_list:
        dend_loc_prox=[]
        dend_loc_dist=[]
        seg_list_prox=[]
        seg_list_dist=[]
            
        if not trunk_origin:
            h.distance(sec=soma)    
            correction = soma.L
        elif len(trunk_origin) == 1:
            h.distance(sec=soma)
            correction = soma.L*trunk_origin[0]
        elif len(trunk_origin) == 2:
            new_sec = find_sec(my_model, trunk_origin[0])
            h.distance(sec=new_sec)
            correction = new_sec.L*trunk_origin[1]
        #set the 0 point of the section as the origin
        for seg in sec:
            dist = h.distance(seg.x, sec=sec) - correction
            if dist > 5 and dist < 50:
                seg_list_prox.append(seg.x)
            if dist > 60 and dist < 126:
                seg_list_dist.append(seg.x)

        if len(seg_list_prox) > 1:
            s = int(np.ceil(len(seg_list_prox)/2.0))
            dend_loc_prox.append(sec.name())
            dend_loc_prox.append(seg_list_prox[s])
            dend_loc_prox.append('prox')
        elif len(seg_list_prox) == 1:
            dend_loc_prox.append(sec.name())
            dend_loc_prox.append(seg_list_prox[0])
            dend_loc_prox.append('prox')

        if len(seg_list_dist) > 1:
            s = int(np.ceil(len(seg_list_dist)/2.0)-1)
            dend_loc_dist.append(sec.name())
            dend_loc_dist.append(seg_list_dist[s])
            dend_loc_dist.append('dist')
        elif len(seg_list_dist) == 1:
            dend_loc_dist.append(sec.name())
            dend_loc_dist.append(seg_list_dist[0])
            dend_loc_dist.append('dist')
        elif len(seg_list_dist) == 0:                # if the dendrite is not long enough to meet the criteria, we stimulate its end
            dend_loc_dist.append(sec.name())
            dend_loc_dist.append(0.9)
            dend_loc_dist.append('dist')

        if dend_loc_prox:
            dend_loc.append(dend_loc_prox)
        if dend_loc_dist:
            dend_loc.append(dend_loc_dist)

    #print('Dendrites and locations to be tested: ', dend_loc)

    return dend_loc



class ModelLoader(sciunit.Model,
                 cap.ProvidesGoodObliques,
                 cap.ReceivesSquareCurrent_ProvidesResponse,
                 cap.ReceivesSynapse,
                 cap.ReceivesMultipleSynapses,
                 cap.ReceivesSquareCurrent_ProvidesResponse_MultipleLocations,
                 cap.ProvidesRecordingLocationsOnTrunk,
                 cap.ProvidesRandomDendriticLocations,
                 cap.ReceivesEPSCstim):


            
    def __init__(self, hocpath='pyramidal_cell_weak_bAP_updated.hoc',
                 name="control", cvode=True):
        """ Constructor. """

        """ This class should be used with Jupyter notebooks"""

        self.model_args = {}
        self.cvode_active = cvode
        self.max_dist_from_soma = 150
        
        self.AMPA_name = "Wghkampa_preML"
        self.NMDA_name = "ghknmda"
        self.presynaptic = {}
        self.release = {}
        self.nc_list = {}
        self.ns_list = {}
        self.ampars = {}
        self.nmdars = {}
       
        self.name = name
        self.start = 150
        self.max_dist_from_soma = 150
        self.v_init = -65
        self.celsius = 34
        self.dt = 0.025
        self.c_step_start = 0.00004
        self.c_step_stop = 0.000004
        self.c_minmax = np.array([0.00004, 0.04])
        self.threshold = -20
        self.stim = None
        self.soma = None
        self.TrunkSecList_name = "trunk_sec_list"
        sciunit.Model.__init__(self, name=self.name)
        self.dend_loc = []  
        self.dend_locations = collections.OrderedDict()
        self.base_directory = './validation_results/'   
        self.ampars = {}
        self.nmdars = {}
        self.positions = {}
        if name == "control" or name == "ctrl":
            self.gAMPA = 1e-5
        else:
            self.gAMPA = 0.75e-5
        if name == "control" or name == "ctrl":
            self.AtoN_ratio = 2.1 # at 6-8 weeks  doi: 10.1113/jphysiol.2008.160929
        else:
            self.AtoN_ratio = 3
        


    def add_synapses(self, sec_name, syn_loc, interval, number, up=True,
                     nmda_syn=True):
        spine_pos = list(self.positions[sec_name].keys())
        which_spine = np.argmin(np.abs(np.array(spine_pos)-syn_loc))
        #add synapse

        if sec_name not in self.ns_list:
            self.ns_list[sec_name] = []
        if sec_name not in self.nc_list:
            self.nc_list[sec_name] = []
        for i in range(number):
            if up:
                my_head = self.positions[sec_name][spine_pos[which_spine+i]][0][0]
            else:
                my_head = self.positions[sec_name][spine_pos[which_spine-i]][0][0]

            if sec_name not in self.ampars:
                self.ampars[sec_name] = []
                if nmda_syn:
                    self.nmdars[sec_name] = []
            scale = 1# h.distance(0, my_head(0.5))/self.max_dist
            ampar = spines.add_synapse_ampa(my_head,
                                            self.gAMPA*scale)
            
            stim, netcon = spines.add_stim(ampar, 1,
                                           interval,
                                           self.start
                                           + (i*interval), 1)
            self.ns_list[sec_name].append(stim)
            self.nc_list[sec_name].append(netcon)
            self.ampars[sec_name].append(ampar)

            if nmda_syn:
                nmdar = spines.add_synapse_nmda(my_head,
                                                scale*self.gAMPA/self.AtoN_ratio)
                stim, netcon = spines.add_stim(nmdar, 1,
                                               interval,
                                               self.start
                                               + (i*interval), 1)
                self.ns_list[sec_name].append(stim)
                self.nc_list[sec_name].append(netcon)
                
                self.nmdars[sec_name].append(nmdar)
     

    def translate(self, sectiontype, distance=0):
        if "soma" in sectiontype:
            return "soma"
        else:
            return False

        
    def initialize(self, args={}):
        save_stdout = sys.stdout
        sys.stdout = open('/dev/stdout', 'w')
        
        if "where_spines" in args:
            where_spines = args["where_spines"]
        else:
            where_spines = ["rad_t1", "rad_t2", "rad_t3"]
        if self.name == "control":
            new_model = spines.TomkoSpines(dend=where_spines,
                                           spine_density=1)
        if self.name == "old" or self.name == "old age":
            new_model = spines.TomkoOld(dend=where_spines,
                                        spine_density=1)
        self.cell = new_model.cell
        self.soma = new_model.soma[0]
        #self.max_dist = new_model.max_dist
        self.positions = new_model.positions
        sys.stdout = save_stdout    #setting output back to normal
        h.celsius = self.celsius
        
       

    def inject_current(self, amp, delay, dur, section_stim,
                       loc_stim, section_rec, loc_rec):

        self.initialize()
        if self.cvode_active:
            h.cvode_active(1)
        else:
            h.cvode_active(0)
        stim_s_name = self.translate(section_stim, distance=0)
        rec_sec_name = self.translate(section_rec, distance=0)
        new_sec = find_sec(self.cell, stim_s_name)
        self.sect_loc_stim = new_sec(float(loc_stim))
        print("- running amplitude: %f on model: %s at: %s(%s)" % (amp,
                                                                   self.name,
                                                                   stim_s_name,
                                                                   loc_stim))

        self.stim = h.IClamp(self.sect_loc_stim)
        self.stim.amp = amp
        self.stim.delay = delay
        self.stim.dur = dur
        new_sec = find_sec(self.cell, rec_sec_name)
        self.sect_loc_rec = new_sec(float(loc_rec))
        rec_t = h.Vector()
        rec_t.record(h._ref_t)
        rec_v = h.Vector()
        rec_v.record(self.sect_loc_rec._ref_v)
        tstop = delay + dur + 200
        h.stdinit()
        h.dt = self.dt
        h.steps_per_ms = 1/self.dt
        h.v_init = self.v_init#-65
        h.celsius = self.celsius
        h.init()
        tstop = delay + dur + 200
        h.continuerun(tstop)
        
        t = np.array(rec_t)
        v = np.array(rec_v)
        return t, v

    def inject_current_record_respons_multiple_loc(self, amp, delay,
                                                   dur, section_stim,
                                                   loc_stim,
                                                   dend_locations):
        self.initialize()
        if self.cvode_active:
            h.cvode_active(1)
        else:
            h.cvode_active(0)


        stim_s_name = self.translate(section_stim, distance=0)
        new_sec = find_sec(self.cell, stim_s_name)
        self.sect_loc_stim = new_sec(float(loc_stim))
        self.sect_loc_rec = new_sec(float(loc_stim))
        print("- running amplitude: %f on model: %s at: %s(%s)" % (amp,
                                                                   self.name,
                                                                   stim_s_name,
                                                                   loc_stim))

        self.stim = h.IClamp(self.sect_loc_stim)

        self.stim.amp = amp
        self.stim.delay = delay
        self.stim.dur = dur

        rec_t = h.Vector()
        rec_t.record(h._ref_t)

        rec_v_stim = h.Vector()
        rec_v_stim.record(self.sect_loc_rec._ref_v)

        rec_v = []
        v = collections.OrderedDict()
        self.dend_loc_rec =[]

        for key, value in dend_locations.items():
            for x in value:
                new_sec = find_sec(self.cell, x[0])
                self.dend_loc_rec.append(new_sec(x[1]))
                rec_v.append(h.Vector())

        for i, sec in enumerate(self.dend_loc_rec):
            rec_v[i].record(sec._ref_v)

        tstop = delay + dur + 200
        h.stdinit()
        h.dt = self.dt
        h.steps_per_ms = 1/self.dt
        h.v_init = self.v_init#-65
        h.celsius = self.celsius
        h.init()
        h.continuerun(tstop)

        t = np.array(rec_t)
        v_stim = np.array(rec_v_stim)


        i = 0
        for key, value in dend_locations.items():
            v[key] = collections.OrderedDict()
            for j in range(len(dend_locations[key])):
                loc_key = (dend_locations[key][j][0], dend_locations[key][j][1])
                # list can not be a key, but tuple can
                v[key][loc_key] = np.array(rec_v[i])
                # the list that specifies dendritic location will be a key too.
                i += 1
        return t, v_stim, v

    def find_trunk_locations(self, distances, tolerance, trunk_origin):
        self.initialize()
        if self.cvode_active:
            h.cvode_active(1)
        else:
            h.cvode_active(0)

        locations = collections.OrderedDict()
        actual_distances = {}

        for sec in self.cell.trunk_sec_list:
            #for seg in sec:
            if not trunk_origin:
                h.distance(sec=self.soma)    
                correction = self.soma.L
            elif len(trunk_origin) == 1:
                h.distance(sec=self.soma)
                correction = self.soma.L*trunk_origin[0]
            elif len(trunk_origin) == 2:
                new_sec = find_sec(self.cell, trunk_origin[0])
                h.distance(sec=new_sec)
                correction = new_sec.L*trunk_origin[1]

            for seg in sec:
                for i in range(0, len(distances)):
                    # if this key doesn't exist it is added with the value: [],
                    # if it exists, value not altered
                    locations.setdefault(distances[i], [])
                    # if the seq is between distance +- 20
                    dist = h.distance(seg.x, sec=sec) - correction
                    if (dist < (distances[i] + tolerance)
                        and dist > (distances[i]- tolerance)): 
                        locations[distances[i]].append([sec.name(),
                                                         seg.x])
                        actual_distances[sec.name(), seg.x] = dist
        return locations, actual_distances

    def get_random_locations(self, num, seed, dist_range, trunk_origin):

        locations=[]
        locations_distances = {}

        self.initialize()
      

        kumm_length_list = []
        kumm_length = 0
        num_of_secs = 0

        for sec in self.cell.trunk_sec_list:
            num_of_secs += sec.nseg
            kumm_length += sec.L
            kumm_length_list.append(kumm_length)

        if num > num_of_secs:
            for sec in self.cell.trunk_sec_list:
                if not trunk_origin:
                    h.distance(sec=self.soma)    
                    correction = self.soma.L
                elif len(trunk_origin) == 1:
                    h.distance(sec=self.soma)
                    correction = self.soma.L*trunk_origin[0]
                elif len(trunk_origin) == 2:
                    new_sec = find_sec(self.cell, trunk_origin[0])
                    h.distance(sec=new_sec)
                for seg in sec:
                    dist = h.distance(seg.x, sec=sec) - correction
                    if dist > dist_range[0] and dist < dist_range[1]:  
                        locations.append([sec.name(), seg.x])
                        locations_distances[sec.name(), seg.x] = dist
        else:
            norm_kumm_length_list = [i/kumm_length_list[-1] for i in kumm_length_list]
            import random

            _num_ = num  # _num_ will be changed
            num_iterations = 0
            random.seed(seed)

            while len(locations) < num and num_iterations < 50 :
                rand_list = [random.random() for j in range(_num_)]

                for rand in rand_list:
                    for i in range(len(norm_kumm_length_list)):
                        if (rand <= norm_kumm_length_list[i]
                            and (rand > norm_kumm_length_list[i-1]
                                 or i==0)):

                            seg_loc = ((rand - norm_kumm_length_list[i-1]) /
                                       (norm_kumm_length_list[i] -
                                        norm_kumm_length_list[i-1]))

                            for l, sec in enumerate(self.cell.trunk_sec_list):
                                if l == i:
                                    segs = [seg.x for seg in sec]
                                    d_seg = [abs(seg.x - seg_loc) for seg in
                                             sec]
                                    min_d_seg = np.argmin(d_seg)
                                    segment = segs[min_d_seg]

                                    if not trunk_origin:
                                        h.distance(sec=self.soma)    
                                        correction = self.soma.L
                                    elif len(trunk_origin) == 1:
                                        h.distance(sec=self.soma)
                                        correction = self.soma.L*trunk_origin[0]
                                    elif len(trunk_origin) == 2:
                                        new_sec = find_sec(self.cell, trunk_origin[0])
                                        h.distance(sec=new_sec)
                                        correction = new_sec.L*trunk_origin[1]
                                    dist = h.distance(segment, sec=sec) - correction
                                    if ([sec.name(), segment] not in locations
                                        and dist >= dist_range[0]
                                        and dist < dist_range[1]):
                                        locations.append([sec.name(),
                                                          segment])
                                        locations_distances[sec.name(),
                                                            segment] = dist
                _num_ = num - len(locations)

                seed += 10
                num_iterations += 1

        return locations, locations_distances

    def find_good_obliques(self, trunk_origin):
        """Used in ObliqueIntegrationTest"""

        self.initialize()
        
        return find_go(self.cell, trunk_origin=trunk_origin)

    def set_netstim_netcon(self, dend_loc, interval, number):
        if dend_loc not in self.ns_list:
            self.ns_list[dend_loc] = []
        if dend_loc not in self.nc_list:
            self.nc_list[dend_loc] = []

        for i in range(number):
        
            ampar = self.ampars[dend_loc][i]
            my_net_con, my_stim = spines.add_stim(ampar, number,
                                                  interval,
                                                  self.start
                                                  + (i*interval), 1)
            self.ns_list[dend_loc].append(my_stim)
            self.nc_list[dend_loc].append(my_net_con)
            nmdar = self.nmdars[dend_loc][i]
            my_net_con, my_stim = spines.add_stim(nmdar, number,
                                                  interval,
                                                  self.start
                                                  + (i*interval), 1)
            self.ns_list[dend_loc].append(my_stim)
            self.nc_list[dend_loc].append(my_net_con)
            
            
    def run_syn(self, dend_loc, interval, number, AMPA_weight):
        """Currently not used - Used to be used in ObliqueIntegrationTest"""
        args = self.model_args
        args["spine_pos"] = {}
        args["spine_pos"][dend_loc[0]] = [dend_loc[1]]
        args["where_spines"] = [dend_loc[0]]
        self.initialise(args)
        if self.cvode_active:
            h.cvode_active(1)
        else:
            h.cvode_active(0)
        self.dendrite = find_sec(self.cell, dend_loc[0])
        self.set_netstim_netcon(dend_loc[0], dend_loc[1], interval, 1)
        self.set_num_weight(0, 1, 1)

        self.sect_loc=self.soma(0.5)

        # initiate recording
        rec_t = h.Vector()
        rec_t.record(h._ref_t)

        rec_v = h.Vector()
        rec_v.record(self.sect_loc._ref_v)

        rec_v_dend = h.Vector()
        rec_v_dend.record(self.dendrite(self.xloc)._ref_v)

        tstop = 500
        h.stdinit()
        h.dt = self.dt
        h.steps_per_ms = 1/self.dt
        h.v_init = self.v_init#-65
        h.celsius = self.celsius
        h.init()
        h.continuerun(tstop)

        # get recordings
        t = np.array(rec_t)
        v = np.array(rec_v)
        v_dend = np.array(rec_v_dend)

        return t, v, v_dend


    def run_multiple_syn(self, dend_loc, interval, number, weight):
        """Used in ObliqueIntegrationTest"""
        self.start = 300
        args = self.model_args
        args = self.model_args
        args["spine_pos"] = {}
        args["spine_pos"][dend_loc[0]] = [dend_loc[1]]
        args["where_spines"] = [dend_loc[0]]
        

        self.initialize(args)
        if self.cvode_active:
            h.cvode_active(1)
        else:
            h.cvode_active(0)

        my_dend_loc = dend_loc[0]
        if dend_loc[1] > 0.5:
            up = False
        else:
            up = True
        self.add_synapses(dend_loc[0], dend_loc[1], interval, number, up=up)
        self.dendrite = find_sec(self.cell, dend_loc[0])
        self.sect_loc = self.soma(0.5)
        self.xloc = dend_loc[1]
        # initiate recording
        rec_t = h.Vector()
        rec_t.record(h._ref_t)

        rec_v = h.Vector()
        rec_v.record(self.sect_loc._ref_v)

        rec_v_dend = h.Vector()
        rec_v_dend.record(self.dendrite(self.xloc)._ref_v)

        tstop = 500
     
        h.dt = self.dt
        h.steps_per_ms = 1/self.dt
        h.v_init = self.v_init#-65
        h.celsius = self.celsius
        h.finitialize(self.v_init)
        h.fcurrent()
        h.continuerun(tstop)
        # get recordings
      
        return np.array(rec_t), np.array(rec_v), np.array(rec_v_dend)

    def run_EPSCstim(self, dend_loc, weight, tau1, tau2):
        """Used in PSPAttenuationTest"""
        args = self.model_args
        args["spine_pos"] = {}
        args["spine_pos"][dend_loc[0]] = [dend_loc[1]]
        args["where_spines"] = [dend_loc[0]]
    
        self.initialize(args)
        if self.cvode_active:
            h.cvode_active(1)
        else:
            h.cvode_active(0)
        
        self.start = 300
        
        self.add_synapses(dend_loc[0], dend_loc[1], 0, 1, nmda_syn=False)
        self.sect_loc = self.soma(0.5)
        self.dendrite = find_sec(self.cell, dend_loc[0])
        if weight == 0:
            self.ampars[dend_loc[0]][0].Pmax = weight
        self.xloc = dend_loc[1]
        # initiate recording
        rec_t = h.Vector()
        rec_t.record(h._ref_t)

        rec_v = h.Vector()
        rec_v.record(self.soma(0.5)._ref_v)

        rec_v_dend = h.Vector()
        rec_v_dend.record(self.dendrite(self.xloc)._ref_v)
        h.stdinit()
        tstop = 450
        h.dt = self.dt
        h.steps_per_ms = 1/self.dt
        h.v_init = self.v_init#-65
        h.celsius = self.celsius
        h.finitialize(self.v_init)
        h.fcurrent()
        h.continuerun(tstop)
        # get recordings
        return np.array(rec_t), np.array(rec_v), np.array(rec_v_dend)

 
