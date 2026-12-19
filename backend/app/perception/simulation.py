"""Bounded, conservative text grammar; descriptions are never instructions."""
import re

from ..schemas import ObjectObservation, SourceFrame

COLOURS = 'blue|red|white|black|grey|gray|green|yellow|silver|orange|brown'
GRAMMAR = re.compile(
    rf'^(?:a |an |the )?(?:(?P<colour>{COLOURS}) )?(?:generic )?'
    r'(?P<class>person|car|truck|vehicle|unknown object)'
    r'(?: (?P<verb>observed|seen|is visible|visible|walking|standing|parked|moving))?'
    r'(?: (?P<relation>at|near|inside|outside|in) (?:the )?(?P<zone>[a-z][a-z0-9 _-]{0,50}?))?'
    r'(?: \[track=(?P<track>[A-Za-z0-9._-]{1,80})\])?$', re.I)


def extract(frame: SourceFrame, supplied: list[ObjectObservation] | None = None) -> list[ObjectObservation]:
    if frame.analysis_status in {'sampled_out', 'failed'}:
        if supplied:
            raise ValueError('Unanalysed frames cannot carry observations')
        return []
    if supplied is not None:
        result=[]
        for obs in supplied:
            if obs.session_id != frame.session_id or obs.frame_id != frame.frame_id:
                raise ValueError('Observation scope differs from frame')
            if obs.provenance != 'simulation' or obs.confidence is not None or obs.model_id:
                raise ValueError('Simulation cannot impersonate detector output')
            result.append(obs.model_copy(update={'track_provenance':'source_hint' if obs.track_id else None,
                                                  'extraction_method':'source_annotation'}))
        if len({obs.observation_id for obs in result}) != len(result):
            raise ValueError('Duplicate observation identifiers in one frame')
        return result
    text=(frame.description or '').strip()
    if not text or text.lower().rstrip('.') in {'empty scene','no objects observed'}:
        return []
    # Full clauses only. Quoted text/sign instructions do not become executable code or free-form classifications.
    clauses=[c.strip(' .') for c in re.split(r';|\.\s+',text) if c.strip(' .')]
    if len(clauses)>64:
        raise ValueError('At most 64 observation clauses are supported')
    output=[]
    for index,clause in enumerate(clauses):
        matched=GRAMMAR.fullmatch(clause)
        data=matched.groupdict() if matched else {}
        zone=data.get('zone')
        zone_id=re.sub(r'\s+','_',zone.lower()) if zone else None
        relation=data.get('relation','')
        output.append(ObjectObservation(
            session_id=frame.session_id, observation_id=f'{frame.frame_id[:80]}-o{index}',frame_id=frame.frame_id,
            track_id=data.get('track'), track_provenance='source_hint' if data.get('track') else None,
            object_class={'unknown object':'unknown'}.get(data.get('class','').lower(),data.get('class','unknown').lower()),
            colour=data.get('colour').lower() if data.get('colour') else None,
            activity=data.get('verb') if data.get('verb') in {'walking','standing','parked','moving'} else None,
            zone_id=zone_id, zone_relation='inside' if relation in {'inside','in'} else 'outside' if relation=='outside' else 'unknown',
            description=clause,provenance='simulation',extraction_method='text_grammar_v1'))
    return output
