"""Finite near-length algorithm tests; no legal or musical acceptance."""
import pytest
from music_pipeline import novelty

P = [60, 64, 62, 67, 65, 69, 67, 60]
D = [1, 1, .5, .5, 2, 1, 1, 1]


def phrase(p=P, d=D):
    return {'id':'owned', 'pitches':list(p), 'durations':list(d)}


def compare(candidate, collection):
    return novelty.near_motif_similarity(candidate, collection)


@pytest.mark.parametrize('transpose,scale', [(0,1),(5,1),(0,2),(-12,.5)])
def test_exact_transpose_and_uniform_retiming(transpose, scale):
    r = compare(phrase([p+transpose for p in P],[d*scale for d in D]), [phrase()])
    assert r['review_required'] and r['matches'][0]['similarity'] == 1
    assert r['algorithm_version'] == 'finite-single-edit-v1'
    assert r['coverage'] == 'COMPLETE_DECLARED_WINDOWS'
    assert not r['worldwide_uniqueness_established']


@pytest.mark.parametrize('index', [0,1,4,8])
def test_one_insertion_and_deletion_in_both_directions(index):
    p = P[:index]+[72]+P[index:]
    d = D[:index]+[.25]+D[index:]
    for a,b in [(phrase(),phrase(p,d)), (phrase(p,d),phrase())]:
        r = compare(a,[b])
        assert r['review_required']
        assert r['matches'][0]['similarity'] >= .9


@pytest.mark.parametrize('p,d', [([60,71,61,80,60,81,62,84],D), (P,[1,4,2,3,5,8,9,7])])
def test_changed_intervals_and_nonuniform_rhythm_are_not_clean_copies(p,d):
    assert not compare(phrase(p,d),[phrase()])['review_required']


def test_short_empty_boundaries_and_explicit_work_failure():
    assert compare(phrase([60,62],[1,1]),[phrase([67,69],[2,2])])['review_required']
    assert compare(phrase(),[])['status'] == 'UNASSESSED_EMPTY_CORPUS'
    assert compare(phrase(list(range(64)),[1]*64),[phrase(list(range(65)),[1]*65)])['review_required']
    short=compare(phrase(),[phrase([60,62],[1,1])])
    assert not short['review_required'] and short['status']=='UNASSESSED_NO_QUALIFIED_WINDOWS'
    invalid_collections: list[object] = [None, {}, [phrase()]*129]
    for bad in invalid_collections:
        with pytest.raises(ValueError):compare(phrase(),bad)
    with pytest.raises(ValueError,match='work budget'):
        compare(phrase(list(range(64)),[1]*64),[phrase(list(range(4096)),[1]*4096)])
    with pytest.raises(ValueError):compare(phrase(list(range(65)),[1]*65),[])
    with pytest.raises(ValueError):compare(phrase(),[phrase(list(range(4097)),[1]*4097)])
    with pytest.raises(ValueError):compare(phrase(),[phrase(list(range(4096)),[1]*4096)]*9)


def test_legacy_equal_length_contract_unchanged():
    r = novelty.motif_similarity(phrase(),[phrase()])
    assert r['matches'][0]['similarity'] == 1
    assert 'algorithm_version' not in r
    assert 'near-length edit matching are not qualified' in r['limitations'][-1]


@pytest.mark.parametrize('p,d', [([True,62],[1,1]),([float('inf'),62],[1,1]),
    ([60,62],[1,float('nan')]),([60,62],[0,1]),([60,62],[1e308,1e308]),([1e308,-1e308],[1,1])])
def test_nonfinite_bool_and_overflow_domain_rejection(p,d):
    with pytest.raises(ValueError):compare(phrase(p,d),[phrase()])
