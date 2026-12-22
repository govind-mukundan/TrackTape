"""Print a read-only, paired CSV of proposed and legacy cuts. No exports."""
import argparse
import csv
import sys
from pathlib import Path

import audio


def compare(folder, gap, threshold, tolerance):
    settings = dict(gap=gap,threshold=threshold,tolerance=tolerance)
    old,_ = audio.analyze(folder,mode=audio.LEGACY,**settings)
    new,_ = audio.analyze(folder,mode=audio.HYBRID,**settings)
    for version, rows, other in [('Legacy',old,new),('Hybrid',new,old)]:
        for i,((a,b),(_,title,artist,_,tick)) in enumerate(rows,1):
            overlaps = [str(j) for j,((x,y),_) in enumerate(other,1) if min(b,y)>max(a,x)]
            exact = any((a,b)==span and t[4]==tick for span,t in other)
            yield [folder.name,version,i,a/50,b/50,(b-a)/50,artist,title,
                   '' if tick is None else tick/50,' '.join(overlaps),
                   'unchanged' if exact else 'changed' if overlaps else 'unmatched']


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('sessions',nargs='+',type=Path)
    parser.add_argument('--gap',type=float,default=1.5)
    parser.add_argument('--threshold',type=float,default=-48)
    parser.add_argument('--tolerance',type=float,default=5)
    args = parser.parse_args()
    writer = csv.writer(sys.stdout)
    writer.writerow(['Session','Mode','Track','Start s','End s','Duration s','Artist','Title',
                     'Metadata s','Overlapping tracks in other mode','Result'])
    for session in args.sessions:
        writer.writerows(compare(session,args.gap,args.threshold,args.tolerance))
        sys.stdout.flush()
