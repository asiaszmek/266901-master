import h5py
import matplotlib.pyplot as plt

idx_dict = {"1spines": 17,
            "2spines": 72,
            "3spines": 97,
            "5spines": 97,
            "8spines": 97,
            }

def make_spine_fig(f_aged_in_vivo, f_aged_in_vitro, fname, label1, label2):
    protocols = list(f_aged_in_vivo.keys())
    spine_keys = sorted(f_aged_in_vivo[protocols[0]].keys(),
                        key=lambda s: int(s.replace('spines', '')))
    stim_spines = list(f_aged_in_vivo[protocols[0]].keys())
    dend_keys = []
    for key in f_aged_in_vivo[protocols[0]][stim_spines[0]].keys():
        if key.startswith("ica_dend_"):
            dend_keys.append(key.replace("ica_dend_", ""))

    figs, axes = [], []

    for dend in dend_keys:
        fig, ax = plt.subplots(1, len(protocols),
                               figsize=(4 * len(protocols), 5))
        figs.append(fig)
        axes.append(ax)


    for l, dend_key in enumerate(dend_keys):
        figs[l].suptitle("Spine")
        for i, protocol in enumerate(protocols):
            
            min_y = []
            for j, spine_key in enumerate(spine_keys):
                ax = axes[l][i]
                grp_aged_in_vivo = f_aged_in_vivo[protocol][spine_key]
                grp_aged_in_vitro = f_aged_in_vitro[protocol][spine_key]

                x = grp_aged_in_vivo['ica_spine_%s_stim_%d'%(dend_key,
                                                             idx_dict[spine_key])]
                l1 = len(x[:])
                ax.plot(grp_aged_in_vivo['t'][l1//2+l1//12:-l1//8], x[l1//2+l1//12:-l1//8],
                        label="%s %s" %
                        (label1, spine_key))
                x = grp_aged_in_vitro['ica_spine_%s_stim_%d'%(dend_key,
                                                              idx_dict[spine_key])]
                l1 = len(x[:])
                ax.plot(grp_aged_in_vitro['t'][l1//2+l1//12:-l1//8], x[l1//2+l1//12:-l1//8],
                        label="%s %s"
                        % (label2, spine_key), linestyle=":") 
                ax.set_title(protocol)

                min_y.append(min(ax.get_ylim()))

                axes[l][i].set_xlabel('Time (ms)')
                axes[l][i].set_ylabel('iCa (mA/cm2)')
        axes[l][-1].legend()    
        plt.tight_layout()
        figs[l].savefig(fname % (dend_key.replace("ica_spine", ""),
                                 fname_aged_in_vivo.replace(".h5", "")),
                        format='png',
                        bbox_inches='tight')

        
def make_dend_fig(f_aged_in_vivo, f_aged_in_vitro, fname, label1, label2):
    protocols = list(f_aged_in_vivo.keys())
    stim_spines = list(f_aged_in_vivo[protocols[0]].keys())
    spine_keys = sorted(f_aged_in_vivo[protocols[0]].keys(),
                        key=lambda s: int(s.replace('spines', '')))
    dend_keys = []
    for key in f_aged_in_vivo[protocols[0]][stim_spines[0]].keys():
        if key.startswith("ica_dend"):
            dend_keys.append(key)

    figs, axes = [], []
        
    for dend in dend_keys:
        fig, ax = plt.subplots(1, len(protocols),
                               figsize=(4 * len(protocols), 5))
        figs.append(fig)
        axes.append(ax)


    for l, dend_key in enumerate(dend_keys):
        figs[l].suptitle("Dendrite")
        for i, protocol in enumerate(protocols):
            min_y = []
            max_y = []
            for j, spine_key in enumerate(spine_keys):
                ax = axes[l][i]
                grp_aged_in_vivo = f_aged_in_vivo[protocol][spine_key]
                ax.plot(grp_aged_in_vivo['t'][:], grp_aged_in_vivo[dend_key][:],
                        label="%s %s "% (label1, spine_key))
                grp_aged_in_vitro = f_aged_in_vitro[protocol][spine_key]
                ax.plot(grp_aged_in_vitro['t'][:],
                        grp_aged_in_vitro[dend_key][:],
                        label="%s %s" % (label2, spine_key),
                        linestyle=":")

                ax.set_title(protocol)
                ax.set_xlabel('Time (ms)')
                ax.set_ylabel('iCa (mA/cm2)')
                
        plt.tight_layout()
        axes[l][-1].legend()
        figs[l].savefig(fname % (dend_key.replace("ica_dend", ""),
                                 fname_aged_in_vivo.replace(".h5","")),
                        format='png', bbox_inches='tight')

        
if __name__ == "__main__":
    fname_aged_in_vivo = "old_age_Caext_1.1_mM_results_dispersed.h5"
    fname_aged_in_vitro = "old_age_results_dispersed.h5"
    fname_aged_comp_spine = "Spine_iCa_comparison_%s_%s_old_age.png"
    fname_aged_comp_dend = "Dend_iCa_comparison_%s_%s_old_age.png"
    f_aged_in_vivo = h5py.File(fname_aged_in_vivo, 'r')
    f_aged_in_vitro = h5py.File(fname_aged_in_vitro, 'r')
    make_spine_fig(f_aged_in_vivo, f_aged_in_vitro, fname_aged_comp_spine,
                   "in vivo", "in vitro")
    make_dend_fig(f_aged_in_vivo, f_aged_in_vitro, fname_aged_comp_dend,
                  "in vivo", "in vitro")


    fname_ctrl_in_vivo = "ctrl_Ca_ext_1.4_results_dispersed.h5"
    fname_ctrl_in_vitro = "results_dispersed.h5"
    fname_ctrl_comp_spine = "Spine_iCa_comparison_%s_%s_old_age.png"
    fname_ctrl_comp_dend = "Dend_iCa_comparison_%s_%s_old_age.png"
    f_ctrl_in_vivo = h5py.File(fname_ctrl_in_vivo, 'r')
    f_ctrl_in_vitro = h5py.File(fname_ctrl_in_vitro, 'r')
    make_spine_fig(f_ctrl_in_vivo, f_ctrl_in_vitro, fname_ctrl_comp_spine,
                   "in vivo", "in vitro")
    make_dend_fig(f_ctrl_in_vivo, f_ctrl_in_vitro, fname_ctrl_comp_dend,
                  "in vivo", "in vitro")
    fname_in_vivo_comp_spine = "Spine_iCa_comparison_%s_%s_ctrl_old_age_in_vivo.png"
    fname_in_vivo_comp_dend = "Dend_iCa_comparison_%s_%s_ctrl_old_age_in_vivo.png"
    make_spine_fig(f_ctrl_in_vivo, f_aged_in_vivo, fname_in_vivo_comp_spine,
                   label1="ctrl", label2="aged")
    make_dend_fig(f_ctrl_in_vivo, f_aged_in_vivo, fname_in_vivo_comp_dend,
                   label1="ctrl", label2="aged")

    fname_in_vitro_comp_spine = "Spine_iCa_comparison_%s_%s_ctrl_old_age_in_vitro.png"
    fname_in_vitro_comp_dend = "Dend_iCa_comparison_%s_%s_ctrl_old_age_in_vitro.png"
    make_spine_fig(f_ctrl_in_vitro, f_aged_in_vitro, fname_in_vitro_comp_spine,
                   label1="ctrl", label2="aged")
    make_dend_fig(f_ctrl_in_vitro, f_aged_in_vitro, fname_in_vitro_comp_dend,
                   label1="ctrl", label2="aged")
