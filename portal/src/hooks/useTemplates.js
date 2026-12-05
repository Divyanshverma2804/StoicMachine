import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import toast from 'react-hot-toast'
import * as api from '../lib/api'

export const useTemplates = () =>
  useQuery({ queryKey: ['templates'], queryFn: api.fetchTemplates, staleTime: 10000 })

export const useTemplateOptions = () =>
  useQuery({ queryKey: ['templateOptions'], queryFn: api.fetchTemplateOptions, staleTime: 30000 })

export const useTemplate = (id) =>
  useQuery({ queryKey: ['template', id], queryFn: () => api.fetchTemplate(id), enabled: !!id })

export const useRerender = () => {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: ({ id, ...body }) => api.rerenderJob(id, body),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['jobs'] }); toast.success('queued for re-render') },
    onError: (e) => toast.error(api.errorText(e, 're-render failed'), { duration: 5000 }),
  })
}

export const useTemplateStats = () =>
  useQuery({ queryKey: ['templateStats'], queryFn: api.fetchTemplateStats, staleTime: 60000 })

export const useAbGroup = (group) =>
  useQuery({ queryKey: ['ab', group], queryFn: () => api.fetchAbGroup(group), enabled: !!group,
             refetchInterval: 8000, retry: false })

export const useAddVariant = () => {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: ({ id, template_id }) => api.addVariant(id, { template_id }),
    onSuccess: (d) => {
      qc.invalidateQueries({ queryKey: ['jobs'] })
      toast.success(`version ${d.job.variant} queued`)
    },
    onError: (e) => toast.error(api.errorText(e, 'could not add a version'), { duration: 5000 }),
  })
}

export const usePickWinner = () => {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: ({ group, jobId }) => api.pickWinner(group, jobId),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['jobs'] })
      qc.invalidateQueries({ queryKey: ['templateStats'] })
      toast.success('kept it, the other version is deleted')
    },
    onError: (e) => toast.error(api.errorText(e, 'could not pick'), { duration: 5000 }),
  })
}

export const useSeries = () =>
  useQuery({ queryKey: ['series'], queryFn: api.fetchSeries, staleTime: 30000 })
