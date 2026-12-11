import os
import argparse

import h5py
import matplotlib.pyplot as plt

idx_dict = {"1spines": 17,
            "2spines": 72,
            "3spines": 97,
            "4spines": 8,
            "5spines": 32,
            "6spines": 17,
            "7spines": 17,
            "8spines": 63,
            "9spines": 17,
            "10spines": 17,
            "15spines": 17,
            "20spines": 17,
            }



def Parser():
    parser = argparse.ArgumentParser(description='Plot Vm at soma')
    parser.add_argument('input', nargs="+",
                        help='input h5 file')
    return parser


if __name__ == "__main__":
    args = Parser().parse_args()
    for FNAME in args.input:
        f = h5py.File(FNAME, 'r')
        print(FNAME)
        protocols = list(f.keys())
        spine_keys = sorted(f[protocols[0]].keys(),
                            key=lambda s: int(s.replace('spines', '')))
        stim_spines = list(f[protocols[0]].keys())
        dend_keys = []
        for key in f[protocols[0]][stim_spines[0]].keys():
            if key.startswith("ica_dend_"):
                dend_keys.append(key.replace("ica_dend_", ""))
        figs, axes = [], []

        for dend in dend_keys:
            fig, ax = plt.subplots(1, len(protocols),
                                   figsize=( 4 * len(protocols), 5))
            figs.append(fig)
            axes.append(ax)

        for l, dend_key in enumerate(dend_keys):
            figs[l].suptitle(dend_key)
            for i, protocol in enumerate(protocols):
                ax = axes[l][i]
                ax.set_title(protocol)
                for j, spine_key in enumerate(spine_keys):
                    grp = f[protocol][spine_key]
                    x = grp['ica_spine_%s_stim_%d'%(dend_key,
                                                    idx_dict[spine_key])]
                    l1 = len(grp['t'][:])
                    ax.plot(grp['t'][:], x[:],
                            label=spine_key)
                ax.set_ylabel('Spine iCa (mA/cm2)')
            ax.set_xlabel('Time (ms)')
            ax.legend()
            plt.tight_layout()
            figs[l].savefig("Spine_iCA_%s_%s.png" %
                            (dend_key.replace("ica_spine", ""),
                             FNAME.replace(".h5", "")), format='png',
                            bbox_inches='tight')
